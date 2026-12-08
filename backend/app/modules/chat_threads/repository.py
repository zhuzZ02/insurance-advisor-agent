from sqlalchemy.ext.asyncio import AsyncSession

from .models import ChatThread
from sqlalchemy import select

from uuid import UUID


class ChatThreadRepository:

    def __init__(self, session:AsyncSession):
        self.session = session

    async def add(self, chat_thread: ChatThread):
        self.session.add(chat_thread)



    async def list_by_user(self, user_id: int) -> list[ChatThread]:
        result = await self.session.scalars(
            select(ChatThread)
            .where(ChatThread.user_id == user_id)
            .order_by(
                ChatThread.updated_at.desc(),
                ChatThread.created_at.desc(),
            )
        )
        return list(result.all())



    async def find_owned(
        self,
        thread_id: UUID,
        user_id: int,
        *,
        lock: bool = False,
        nowait: bool = False,
    ) -> ChatThread | None:
        query = select(ChatThread).where(
            ChatThread.id == thread_id,
            ChatThread.user_id == user_id,
        )
        return await self.session.scalar(query.with_for_update(nowait=nowait) if lock else query)

    async def delete(self, thread: ChatThread) -> None:
        await self.session.delete(thread)
