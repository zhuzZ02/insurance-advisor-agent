from uuid import UUID

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat_threads.exceptions import ChatThreadNotFoundError
from app.modules.chat_threads.models import ChatThread
from app.modules.chat_threads.repository import ChatThreadRepository
from app.modules.chat_threads.schemas import ChatHistoryResponse, ChatInterruptResponse, ChatMessageResponse


class ChatThreadService:
    def __init__(self, session: AsyncSession, agent: CompiledStateGraph):
        self.session = session
        self.repository = ChatThreadRepository(session)
        self.agent = agent

    async def add(self, user_id: int, title: str) -> ChatThread:
        async with self.session.begin():
            chat_thread = ChatThread(user_id=user_id, title=title)
            await self.repository.add(chat_thread)
        return chat_thread

    async def list_by_user(self, user_id: int) -> list[ChatThread]:
        return await self.repository.list_by_user(user_id)

    async def _get_owned(self, thread_id: UUID, user_id: int, *, lock: bool = False) -> ChatThread:
        thread = await self.repository.find_owned(thread_id, user_id, lock=lock)
        if thread is None:
            raise ChatThreadNotFoundError
        return thread

    async def rename(self, thread_id: UUID, user_id: int, title: str) -> ChatThread:
        async with self.session.begin():
            thread = await self._get_owned(thread_id, user_id, lock=True)
            thread.title = title
            await self.session.flush()
            await self.session.refresh(thread)
        return thread

    async def delete(self, thread_id: UUID, user_id: int) -> None:
        async with self.session.begin():
            thread = await self._get_owned(thread_id, user_id, lock=True)
            await self.repository.delete(thread)
            await self.agent.checkpointer.adelete_thread(str(thread_id))

    async def get_history(self, thread_id: UUID, user_id: int) -> ChatHistoryResponse:
        await self._get_owned(thread_id, user_id)
        config = {"configurable": {"thread_id": str(thread_id)}}
        snapshot = await self.agent.aget_state(config)

        messages = []
        sources = {}
        for message in snapshot.values.get("messages", []):
            if isinstance(message, HumanMessage):
                sources.clear()
                role = "user"
            elif isinstance(message, ToolMessage) and isinstance(message.artifact, dict):
                for source in message.artifact.get("sources", []):
                    sources[source["id"]] = source
                continue
            elif isinstance(message, AIMessage) and not message.tool_calls:
                role = "assistant"
            else:
                continue
            if message.text:
                messages.append(ChatMessageResponse(
                    role=role, content=message.text, id=message.id, sources=list(sources.values()),
                ))
                sources.clear()

        return ChatHistoryResponse(
            thread_id=thread_id, messages=messages,
            pending_interrupts=[ChatInterruptResponse(interrupt_id=item.id, data=item.value)
                                for item in snapshot.interrupts],
        )
