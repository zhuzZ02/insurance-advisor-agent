from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from langchain_milvus import Milvus

    from app.rag.pipeline import RAGPipeline
    from app.rag.retriever import ParentChunkRetriever

_resources: tuple["Milvus", "RAGPipeline | None", "ParentChunkRetriever"] | None = None


def init_rag() -> None:
    global _resources
    if _resources is not None:
        return

    from langchain_milvus import BM25BuiltInFunction, Milvus
    from langchain_ollama import OllamaEmbeddings

    from app.core.config import settings
    from app.rag.pipeline import RAGPipeline
    from app.rag.retriever import ParentChunkRetriever

    embeddings = OllamaEmbeddings(model="qwen3-embedding:0.6b", dimensions=1024)
    vector_store = Milvus(
        embedding_function=embeddings, collection_name="insurance_collection",
        builtin_function=BM25BuiltInFunction(analyzer_params={"type": "chinese"}),
        vector_field=["dense", "sparse"], connection_args={"uri": settings.rag.milvus_url}, auto_id=True,
    )
    try:
        pipeline = RAGPipeline(vector_store) if settings.rag.mineru_token else None
        retriever = ParentChunkRetriever(vector_store)
    except BaseException:
        vector_store.client.close()
        raise
    _resources = vector_store, pipeline, retriever
    globals()["retriever"] = retriever
    if pipeline is not None:
        globals()["pipeline"] = pipeline


def get_retriever() -> "ParentChunkRetriever":
    if _resources is None:
        init_rag()
    return _resources[2]


def __getattr__(name: str):
    if name == "pipeline":
        init_rag()
        if _resources[1] is None:
            raise AttributeError("配置 MINERU_TOKEN 后才可使用文档入库")
        return _resources[1]
    if name == "retriever":
        return get_retriever()
    raise AttributeError(name)


def close_rag() -> None:
    global _resources
    if _resources is not None:
        vector_store, pipeline, _ = _resources
        _resources = None
        globals().pop("pipeline", None)
        globals().pop("retriever", None)
        try:
            if pipeline is not None:
                pipeline.close()
        finally:
            vector_store.client.close()
