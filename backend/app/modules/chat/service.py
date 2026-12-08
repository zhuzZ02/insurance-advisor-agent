from collections.abc import AsyncIterator
from uuid import UUID

from fastapi.sse import ServerSentEvent
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from langgraph.stream.transformers import CustomTransformer
from langgraph.types import Command, StateSnapshot
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.schemas import InsuranceAgentContext
from app.core.exceptions import ConflictError
from app.core.logging import get_logger
from app.modules.chat.schemas import ChatRequest, ChatResumeRequest
from app.modules.chat_threads.exceptions import ChatThreadNotFoundError
from app.modules.chat_threads.repository import ChatThreadRepository

logger = get_logger(__name__)


class ChatService:
    def __init__(self, session: AsyncSession, agent: CompiledStateGraph):
        self.repository = ChatThreadRepository(session)
        self.agent = agent

    async def prepare(self, user_id: int, thread_id: UUID) -> tuple[RunnableConfig, StateSnapshot]:
        # 数据库行锁覆盖整个 SSE 请求，跨进程阻止同一会话并行写入检查点。
        try:
            thread = await self.repository.find_owned(thread_id, user_id, lock=True, nowait=True)
        except DBAPIError as exc:
            if getattr(exc.orig, "sqlstate", None) == "55P03":
                raise ConflictError("会话正在处理另一项请求") from exc
            raise
        if thread is None:
            raise ChatThreadNotFoundError
        config: RunnableConfig = {"configurable": {"thread_id": str(thread_id)}}
        return config, await self.agent.aget_state(config)

    @staticmethod
    def new_input(request: ChatRequest, snapshot: StateSnapshot) -> dict:
        if snapshot.interrupts:
            raise ConflictError("会话有待处理的确认，请先批准或拒绝")
        if snapshot.next:
            raise ConflictError("上一轮对话尚未完成，请先重试")
        return {"messages": [HumanMessage(content=request.message)]}

    @staticmethod
    def resume_input(request: ChatResumeRequest, snapshot: StateSnapshot) -> Command:
        if not any(item.id == request.interrupt_id for item in snapshot.interrupts):
            raise ConflictError("指定的确认已处理或不存在")
        return Command(resume={request.interrupt_id: request.decision})

    async def chat_stream(
        self, user_id: int, thread_id: UUID, config: RunnableConfig, graph_input: dict | Command | None,
    ) -> AsyncIterator[ServerSentEvent]:
        try:
            stream = await self.agent.astream_events(
                graph_input, config, context=InsuranceAgentContext(user_id, thread_id),
                version="v3", transformers=[CustomTransformer], durability="sync",
            )
            sent_interrupts = set()
            async with stream:
                async for event in stream:
                    method = event["method"]
                    params = event["params"]
                    data = params["data"]
                    if method == "messages":
                        message, metadata = data
                        if isinstance(message, AIMessage):
                            if message.text and not message.tool_calls:
                                yield ServerSentEvent(data=message.text, event="message")
                        elif isinstance(message, dict) and metadata.get("langgraph_node") != "route":
                            text = (message.get("delta") or {}).get("text")
                            if text:
                                yield ServerSentEvent(data=text, event="message")
                    elif method == "custom" and data.get("type") in {"clause_sources", "human_handoff"}:
                        yield ServerSentEvent(data=data, event="additional_info")
                    elif method == "values" and not params["namespace"]:
                        for item in params.get("interrupts", ()):
                            if item.id not in sent_interrupts:
                                sent_interrupts.add(item.id)
                                yield ServerSentEvent(data={"interrupt_id": item.id, "data": item.value}, event="interrupt")
        except Exception:
            logger.exception("会话执行失败", thread_id=str(thread_id))
            yield ServerSentEvent(data={"code": "CHAT_FAILED", "message": "会话执行失败，请重试"}, event="error")
        yield ServerSentEvent(data="[DONE]", event="done")
