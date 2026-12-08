from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.modules.claims.models import ClaimRecord
from app.modules.claims.repository import ClaimRepository
from app.modules.claims.schemas import ClaimGuide, ClaimRecordData
from app.modules.policies.models import InsurancePolicy
from app.modules.policies.service import PolicyService


class ClaimService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = ClaimRepository(session)
        self.policies = PolicyService(session)

    async def list_claims(self, user_id: int, policy_id: UUID | None = None) -> list[ClaimRecord]:
        if policy_id is not None:
            await self.policies.get_policy(user_id, policy_id)
        return await self.repository.list_by_user(user_id, policy_id)

    async def get_claim(self, user_id: int, claim_id: UUID) -> ClaimRecord:
        claim = await self.repository.find_owned(claim_id, user_id)
        if claim is None:
            raise NotFoundError("理赔记录不存在")
        return claim

    async def get_guide(self, user_id: int, policy_id: UUID) -> ClaimGuide:
        policy = await self.policies.get_policy(user_id, policy_id)
        guidance = policy.claim_guidance or {
            "materials": ["保单或保单号", "申请人身份证明", "承保机构要求的事故或诊疗证明"],
            "steps": ["向保单上的承保机构报案并核对适用材料", "按承保机构指引提交材料并查询进度"],
        }
        return ClaimGuide(
            policy_id=policy.id, product_id=policy.product_id, insurer=policy.insurer,
            clause_url=f"/api/v1/products/{policy.product_id}/clause",
            source="insurer" if policy.claim_guidance else "general", **guidance,
        )

    async def record_status(self, data: ClaimRecordData) -> None:
        async with self.session.begin():
            if await self.session.get(InsurancePolicy, data.policy_id) is None:
                raise NotFoundError("保单不存在")
            await self.repository.record_status(data)
