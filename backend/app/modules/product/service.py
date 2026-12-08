from decimal import Decimal
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import APP_ROOT
from app.core.exceptions import InvalidInputError, NotFoundError
from app.modules.product.repository import ProductRepository

from app.modules.product.models import Product


class ProductService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = ProductRepository(session)

    async def get_product(self, product_id: int, *, active_only: bool = True) -> Product:
        if not 0 < product_id < 2**63:
            raise NotFoundError("保险产品不存在或已下架")
        product = await self.repository.find_by_id(product_id)
        if product is None or (active_only and product.status != "active"):
            raise NotFoundError("保险产品不存在或已下架")
        return product

    async def get_clause_file(self, product_id: int) -> Path:
        product = await self.get_product(product_id, active_only=False)
        directory = (APP_ROOT / "data" / "raw" / "kb").resolve()
        path = (directory / product.clause_name).resolve()
        if path.parent != directory or path.suffix.lower() != ".pdf" or not path.is_file():
            raise NotFoundError("条款原文不存在")
        return path

    async def list_products(
        self,
        category: str | None = None,
    ):
        return await self.repository.find_by_category(category)


    async def list_candidates(
        self,
        categories: list[str],
        premium_min: Decimal | None,
        limit_per_category: int,
    ) -> list[Product]:
        if not 1 <= limit_per_category <= 50:
            raise InvalidInputError("每个险种的候选产品数量须在 1 到 50 之间")
        candidate_products: list[Product] = []

        for category in dict.fromkeys(categories):
            products = await self.repository.find_limited_by_category(
                category=category,
                premium_min=premium_min,
                limit=limit_per_category,
            )
            candidate_products.extend(products)

        return candidate_products
