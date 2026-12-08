from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUserId
from app.infra.database import get_session
from app.modules.claims.schemas import ClaimGuide, ClaimResponse
from app.modules.claims.service import ClaimService

router = APIRouter(prefix="/api/v1", tags=["claims"])


def get_service(session: AsyncSession = Depends(get_session)) -> ClaimService:
    return ClaimService(session)


@router.get("/claims", response_model=list[ClaimResponse])
async def list_claims(user_id: CurrentUserId, policy_id: UUID | None = None,
                      service: ClaimService = Depends(get_service)):
    return await service.list_claims(user_id, policy_id)


@router.get("/claims/{claim_id}", response_model=ClaimResponse)
async def get_claim(claim_id: UUID, user_id: CurrentUserId, service: ClaimService = Depends(get_service)):
    return await service.get_claim(user_id, claim_id)


@router.get("/policies/{policy_id}/claim-guide", response_model=ClaimGuide)
async def get_guide(policy_id: UUID, user_id: CurrentUserId, service: ClaimService = Depends(get_service)):
    return await service.get_guide(user_id, policy_id)
