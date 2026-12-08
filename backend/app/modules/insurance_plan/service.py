from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InvalidInputError, NotFoundError
from app.modules.insurance_plan.models import InsurancePlan
from app.modules.insurance_plan.repository import InsurancePlanRepository
from app.modules.insurance_plan.schemas import (
    InsurancePlanCreate, InsurancePlanDetail, InsurancePlanItemResponse, InsurancePlanResponse,
)
from app.modules.product.repository import ProductRepository
from app.modules.product.schemas import ProductResponse


class InsurancePlanService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = InsurancePlanRepository(session)

    async def confirmed_product_data(self, data: InsurancePlanCreate) -> InsurancePlanCreate:
        ids = list(dict.fromkeys(item.product_id for item in data.items))
        products = {
            product.id: product for product in await ProductRepository(self.session).find_active_by_ids(ids)
        }
        if len(products) != len(ids):
            raise InvalidInputError("方案中包含不存在或已下架的产品")
        return data.model_copy(update={"items": [
            item.model_copy(update={"product_name": products[item.product_id].name,
                                    "category": products[item.product_id].category})
            for item in data.items
        ]})

    async def create_plan(
        self,
        user_id: int,
        data: InsurancePlanCreate,
        plan_id: UUID | None = None,
    ) -> UUID:
        async with self.session.begin():
            if plan_id is not None:
                existing = await self.repository.find_owned(plan_id, user_id)
                if existing is not None:
                    return existing.id
            if not await self.repository.user_exists(user_id):
                raise NotFoundError("当前用户不存在，无法保存方案")
            data = await self.confirmed_product_data(data)
            plan = await self.repository.create(user_id, data, plan_id)
        return plan.id

    async def list_plans(self, user_id: int) -> list[InsurancePlan]:
        return await self.repository.list_by_user(user_id)

    async def get_plan(self, user_id: int, plan_id: UUID) -> InsurancePlanDetail:
        plan = await self.repository.find_owned(plan_id, user_id)
        if plan is None:
            raise NotFoundError("保险方案不存在")
        items = [InsurancePlanItemResponse(
            id=item.id, product=ProductResponse.model_validate(product), priority=item.priority,
            recommendation_reason=item.recommendation_reason,
            annual_premium_budget=item.annual_premium_budget, status=item.status,
        ) for item, product in await self.repository.list_products(plan_id)]
        return InsurancePlanDetail(**InsurancePlanResponse.model_validate(plan).model_dump(), items=items)
