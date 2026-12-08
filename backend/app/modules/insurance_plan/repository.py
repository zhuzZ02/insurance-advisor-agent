from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.insurance_plan.models import (
    InsurancePlan,
    InsurancePlanItem,
    User,
)
from app.modules.insurance_plan.schemas import InsurancePlanCreate
from app.modules.product.models import Product


class InsurancePlanRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def user_exists(self, user_id: int) -> bool:
        return await self.session.get(User, user_id) is not None

    async def create(
        self,
        user_id: int,
        data: InsurancePlanCreate,
        plan_id: UUID | None = None,
    ) -> InsurancePlan:
        # 1.计算方案年缴总预算
        item_budgets = [
            item.annual_premium_budget
            for item in data.items
            if item.annual_premium_budget is not None
        ]
        annual_premium_budget = (
            sum(item_budgets, Decimal("0"))
            if item_budgets
            else None
        )

        # 2.保存保险方案
        plan = InsurancePlan(
            id=plan_id,
            user_id=user_id,
            plan_name=data.plan_name,
            summary=data.summary,
            insured_profile=data.insured_profile,
            annual_premium_budget=annual_premium_budget,
        )
        self.session.add(plan)
        await self.session.flush()

        # 3.保存方案项
        plan_items = [
            InsurancePlanItem(
                plan_id=plan.id,
                product_id=item.product_id,
                priority=item.priority,
                recommendation_reason=item.recommendation_reason,
                annual_premium_budget=item.annual_premium_budget,
            )
            for item in data.items
        ]
        self.session.add_all(plan_items)
        return plan

    async def list_by_user(self, user_id: int) -> list[InsurancePlan]:
        result = await self.session.scalars(select(InsurancePlan).where(
            InsurancePlan.user_id == user_id,
        ).order_by(InsurancePlan.created_at.desc(), InsurancePlan.id))
        return list(result)

    async def find_owned(self, plan_id: UUID, user_id: int, *, lock: bool = False) -> InsurancePlan | None:
        query = select(InsurancePlan).where(InsurancePlan.id == plan_id, InsurancePlan.user_id == user_id)
        return await self.session.scalar(query.with_for_update() if lock else query)

    async def find_owned_item(self, item_id: UUID, user_id: int) -> InsurancePlanItem | None:
        return await self.session.scalar(select(InsurancePlanItem).join(InsurancePlan).where(
            InsurancePlanItem.id == item_id, InsurancePlan.user_id == user_id,
        ))

    async def list_items(self, plan_id: UUID) -> list[InsurancePlanItem]:
        return list(await self.session.scalars(select(InsurancePlanItem).where(
            InsurancePlanItem.plan_id == plan_id,
        )))

    async def list_products(self, plan_id: UUID):
        result = await self.session.execute(select(InsurancePlanItem, Product).join(Product).where(
            InsurancePlanItem.plan_id == plan_id,
        ).order_by(InsurancePlanItem.priority, InsurancePlanItem.id))
        return result.all()
