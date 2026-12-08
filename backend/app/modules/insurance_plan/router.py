from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUserId
from app.infra.database import get_session
from app.modules.insurance_plan.schemas import InsurancePlanDetail, InsurancePlanResponse
from app.modules.insurance_plan.service import InsurancePlanService

router = APIRouter(prefix="/api/v1/insurance-plans", tags=["insurance-plans"])


def get_service(session: AsyncSession = Depends(get_session)) -> InsurancePlanService:
    return InsurancePlanService(session)


@router.get("", response_model=list[InsurancePlanResponse])
async def list_plans(user_id: CurrentUserId, service: InsurancePlanService = Depends(get_service)):
    return await service.list_plans(user_id)


@router.get("/{plan_id}", response_model=InsurancePlanDetail)
async def get_plan(
    plan_id: UUID, user_id: CurrentUserId, service: InsurancePlanService = Depends(get_service),
):
    return await service.get_plan(user_id, plan_id)
