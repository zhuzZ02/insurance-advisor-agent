from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.orders.models import InsuranceOrder


class OrderRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    def add(self, order: InsuranceOrder) -> None:
        self.session.add(order)

    async def find_by_quote(self, quote_id: UUID) -> InsuranceOrder | None:
        return await self.session.scalar(select(InsuranceOrder).where(InsuranceOrder.quote_id == quote_id))

    async def find(self, order_id: UUID, user_id: int | None = None, *, lock: bool = False) -> InsuranceOrder | None:
        query = select(InsuranceOrder).where(InsuranceOrder.id == order_id)
        if user_id is not None:
            query = query.where(InsuranceOrder.user_id == user_id)
        return await self.session.scalar(query.with_for_update() if lock else query)

    async def list_by_user(self, user_id: int) -> list[InsuranceOrder]:
        orders = await self.session.scalars(select(InsuranceOrder).where(
            InsuranceOrder.user_id == user_id,
        ).order_by(InsuranceOrder.created_at.desc(), InsuranceOrder.id))
        return list(orders)

    async def list_item_statuses(self, plan_item_id: UUID) -> set[str]:
        return set(await self.session.scalars(select(InsuranceOrder.status).where(
            InsuranceOrder.plan_item_id == plan_item_id,
        )))

    async def list_submitted(self) -> list[InsuranceOrder]:
        orders = await self.session.scalars(select(InsuranceOrder).where(
            InsuranceOrder.status.in_(("submitted", "processing")),
        ).order_by(InsuranceOrder.created_at, InsuranceOrder.id))
        return list(orders)
