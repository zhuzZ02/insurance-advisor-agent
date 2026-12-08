from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUserId
from app.infra.database import get_session
from app.modules.human_handoff.schemas import HandoffResponse
from app.modules.human_handoff.service import HandoffService

router = APIRouter(prefix="/api/v1/handoff-requests", tags=["human-handoff"])


@router.get("", response_model=list[HandoffResponse])
async def list_handoff_requests(user_id: CurrentUserId, session: AsyncSession = Depends(get_session)):
    return await HandoffService(session).list_requests(user_id)
