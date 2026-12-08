from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUserId
from app.infra.database import get_session
from app.modules.policies.schemas import PolicyResponse
from app.modules.policies.service import PolicyService

router = APIRouter(prefix="/api/v1/policies", tags=["policies"])


def get_service(session: AsyncSession = Depends(get_session)) -> PolicyService:
    return PolicyService(session)


@router.get("", response_model=list[PolicyResponse])
async def list_policies(user_id: CurrentUserId, service: PolicyService = Depends(get_service)):
    return await service.list_policies(user_id)


@router.get("/{policy_id}", response_model=PolicyResponse)
async def get_policy(policy_id: UUID, user_id: CurrentUserId, service: PolicyService = Depends(get_service)):
    return await service.get_policy(user_id, policy_id)
