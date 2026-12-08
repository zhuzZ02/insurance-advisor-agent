import argparse
import asyncio
import functools
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from langchain_milvus import BM25BuiltInFunction, Milvus
from langchain_ollama import OllamaEmbeddings

from app.core.config import settings
from app.core.logging import get_logger
from app.infra.database import close_database, AsyncSessionFactory
from app.modules.product.models import Product
from app.modules.product.repository import ProductRepository
from app.rag.pipeline import RAGPipeline


logger = get_logger(__name__)


def create_vector_store() -> Milvus:
    embeddings = OllamaEmbeddings(
        model="qwen3-embedding:0.6b",
        dimensions=1024,
    )
    return Milvus(
        embedding_function=embeddings,
        collection_name="insurance_collection",
        builtin_function=BM25BuiltInFunction(
            analyzer_params={"type": "chinese"}
        ),
        vector_field=["dense", "sparse"],
        connection_args={"uri": settings.rag.milvus_url},
        auto_id=True,
    )


async def find_products(product_id: int | None) -> list[Product]:
    async with AsyncSessionFactory() as session:
        repository = ProductRepository(session)
        if product_id is not None:
            product = await repository.find_by_id(product_id)
            if product is None:
                raise ValueError(f"产品 {product_id} 不存在")
            return [product]
        return await repository.find_by_category()


async def main(product_id: int | None) -> None:
    if not settings.rag.mineru_token:
        raise SystemExit("请先在 backend/.env 配置 MINERU_TOKEN")
    vector_store = create_vector_store()
    pipeline = RAGPipeline(vector_store)

    # MinerU SDK 单文件默认只等待 300 秒。保险条款包含大量表格，
    # 个别文件的服务端解析时间可能超过该值；这里只延长轮询等待时间，
    # 不改变上传和解析参数。
    extract = pipeline._mineru.extract
    pipeline._mineru.extract = functools.partial(extract, timeout=1200)

    try:
        products = await find_products(product_id)
        kb_dir = PROJECT_ROOT / "data" / "raw" / "kb"
        missing_files = [
            product.clause_name
            for product in products
            if not (kb_dir / product.clause_name).is_file()
        ]
        if missing_files:
            raise FileNotFoundError(
                "本地缺少数据库产品对应的条款文件: "
                + ", ".join(missing_files)
            )

        # 只根据向量库中已经存在的 product_id 判断是否需要补充。
        # Milvus 的单次 query 最大窗口为 16384，足够覆盖本项目当前数据量，
        # 同时避免使用过大的 limit 导致 query 直接失败。
        existing_product_ids: set[int] = set()
        if vector_store.client.has_collection(vector_store.collection_name):
            rows = vector_store.client.query(
                collection_name=vector_store.collection_name,
                filter="product_id >= 0",
                output_fields=["product_id"],
                limit=16384,
            )
            existing_product_ids = {
                int(row["product_id"])
                for row in rows
                if row.get("product_id") is not None
            }

        # 已存在任意向量记录的产品全部跳过，只补充尚未写入向量库的条款。
        pending_products = [
            product
            for product in products
            if product.id not in existing_product_ids
        ]
        logger.info("开始构建RAG知识库", product_count=len(products))
        logger.info(
            "跳过已存在的产品向量",
            existing_product_count=len(existing_product_ids),
            pending_product_count=len(pending_products),
        )

        for index, product in enumerate(pending_products, start=1):
            logger.info(
                "开始处理保险产品",
                progress=f"{index}/{len(pending_products)}",
                product_id=product.id,
                product_name=product.name,
            )
            await pipeline.ingest(product)

        logger.info(
            "RAG知识库构建完成",
            total_product_count=len(products),
            newly_ingested_product_count=len(pending_products),
            skipped_product_count=len(products) - len(pending_products),
        )
    finally:
        pipeline.close()
        vector_store.client.close()
        await close_database()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="从本地 PDF 建立条款检索索引")
    parser.add_argument("--product-id", type=int, help="只导入指定产品的条款")
    asyncio.run(main(parser.parse_args().product_id))
