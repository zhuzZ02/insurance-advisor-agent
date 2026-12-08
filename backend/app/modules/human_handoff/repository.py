from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.human_handoff.models import HandoffRequest


class HandoffRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def record(self, user_id: int, thread_id: UUID, message_id: str, message: str) -> HandoffRequest:
        statement = insert(HandoffRequest).values(
            user_id=user_id, thread_id=thread_id, message_id=message_id, message=message,
        ).on_conflict_do_nothing(index_elements=[HandoffRequest.thread_id, HandoffRequest.message_id])
        await self.session.execute(statement)
        return (await self.session.scalars(select(HandoffRequest).where(
            HandoffRequest.user_id == user_id, HandoffRequest.thread_id == thread_id,
            HandoffRequest.message_id == message_id,
        ))).one()

    async def list_by_user(self, user_id: int) -> list[HandoffRequest]:
        result = await self.session.scalars(select(HandoffRequest).where(
            HandoffRequest.user_id == user_id,
        ).order_by(HandoffRequest.created_at.desc(), HandoffRequest.id))
        return list(result)

    async def list_pending(self) -> list[HandoffRequest]:
        result = await self.session.scalars(select(HandoffRequest).where(
            HandoffRequest.status != "resolved",
        ).order_by(HandoffRequest.created_at, HandoffRequest.id))
        return list(result)

    async def find_for_update(self, request_id: UUID) -> HandoffRequest | None:
        return await self.session.scalar(select(HandoffRequest).where(
            HandoffRequest.id == request_id,
        ).with_for_update())
