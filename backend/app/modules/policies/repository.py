from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.policies.models import InsurancePolicy


class PolicyRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_by_user(self, user_id: int) -> list[InsurancePolicy]:
        result = await self.session.scalars(select(InsurancePolicy).where(
            InsurancePolicy.user_id == user_id,
        ).order_by(InsurancePolicy.coverage_start.desc(), InsurancePolicy.id))
        return list(result)

    async def find_owned(self, policy_id: UUID, user_id: int) -> InsurancePolicy | None:
        return await self.session.scalar(select(InsurancePolicy).where(
            InsurancePolicy.id == policy_id, InsurancePolicy.user_id == user_id,
        ))

    async def find_by_order(self, order_id: UUID) -> InsurancePolicy | None:
        return await self.session.scalar(select(InsurancePolicy).where(InsurancePolicy.order_id == order_id))

    def add(self, policy: InsurancePolicy) -> None:
        self.session.add(policy)
