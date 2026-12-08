from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.human_handoff.models import HandoffRequest
from app.modules.human_handoff.repository import HandoffRepository
from app.modules.human_handoff.schemas import HandoffStatus


class HandoffService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = HandoffRepository(session)

    async def create(self, user_id: int, thread_id: UUID, message_id: str, message: str) -> HandoffRequest:
        async with self.session.begin():
            return await self.repository.record(user_id, thread_id, message_id, message)

    async def list_requests(self, user_id: int) -> list[HandoffRequest]:
        return await self.repository.list_by_user(user_id)

    async def list_pending(self) -> list[HandoffRequest]:
        return await self.repository.list_pending()

    async def update_status(self, request_id: UUID, status: HandoffStatus) -> None:
        async with self.session.begin():
            request = await self.repository.find_for_update(request_id)
            if request is None:
                raise NotFoundError("人工客服请求不存在")
            if request.status == status:
                return
            if (request.status, status) not in {("pending", "in_progress"), ("in_progress", "resolved")}:
                raise ConflictError("当前人工客服请求状态无法执行此操作")
            request.status = status
