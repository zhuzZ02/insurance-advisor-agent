from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.claims.models import ClaimRecord
from app.modules.claims.schemas import ClaimRecordData
from app.modules.policies.models import InsurancePolicy


class ClaimRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_by_user(self, user_id: int, policy_id: UUID | None = None) -> list[ClaimRecord]:
        query = select(ClaimRecord).join(InsurancePolicy).where(InsurancePolicy.user_id == user_id)
        if policy_id is not None:
            query = query.where(ClaimRecord.policy_id == policy_id)
        rows = await self.session.scalars(query.order_by(ClaimRecord.reported_at.desc(), ClaimRecord.id))
        return list(rows)

    async def find_owned(self, claim_id: UUID, user_id: int) -> ClaimRecord | None:
        return await self.session.scalar(select(ClaimRecord).join(InsurancePolicy).where(
            ClaimRecord.id == claim_id, InsurancePolicy.user_id == user_id,
        ))

    async def record_status(self, record: ClaimRecordData) -> None:
        statement = insert(ClaimRecord).values(**record.model_dump())
        await self.session.execute(statement.on_conflict_do_update(
            index_elements=[ClaimRecord.policy_id, ClaimRecord.claim_number],
            set_={
                "claim_type": statement.excluded.claim_type, "status": statement.excluded.status,
                "status_note": statement.excluded.status_note, "reported_at": statement.excluded.reported_at,
                "updated_at": statement.excluded.updated_at,
            },
            where=statement.excluded.reported_at > ClaimRecord.reported_at,
        ))
