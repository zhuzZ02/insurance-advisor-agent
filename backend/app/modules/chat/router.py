from collections.abc import AsyncIterator
from dataclasses import dataclass

from fastapi import APIRouter, Depends, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import CurrentUserId
from app.core.exceptions import ConflictError
from app.infra.database import get_session
from app.modules.chat.schemas import ChatRequest, ChatResumeRequest, ChatThreadRequest
from app.modules.chat.service import ChatService

router = APIRouter(prefix="/api/v1/chat", tags=["与AI对话接口"])


def get_chat_service(request: Request, session: AsyncSession = Depends(get_session)) -> ChatService:
    return ChatService(session, request.app.state.agent)


@dataclass
class PreparedChat:
    service: ChatService
    config: RunnableConfig
    graph_input: dict | Command | None


async def prepare_chat(
    request: ChatRequest, user_id: CurrentUserId, service: ChatService = Depends(get_chat_service),
) -> PreparedChat:
    config, snapshot = await service.prepare(user_id, request.thread_id)
    return PreparedChat(service, config, service.new_input(request, snapshot))


async def prepare_resume(
    request: ChatResumeRequest, user_id: CurrentUserId, service: ChatService = Depends(get_chat_service),
) -> PreparedChat:
    config, snapshot = await service.prepare(user_id, request.thread_id)
    return PreparedChat(service, config, service.resume_input(request, snapshot))


async def prepare_retry(
    request: ChatThreadRequest, user_id: CurrentUserId, service: ChatService = Depends(get_chat_service),
) -> PreparedChat:
    config, snapshot = await service.prepare(user_id, request.thread_id)
    if snapshot.interrupts or not snapshot.next:
        raise ConflictError("当前会话没有可重试的任务")
    return PreparedChat(service, config, None)


@router.post("", response_class=EventSourceResponse)
async def chat(request: ChatRequest, user_id: CurrentUserId, prepared: PreparedChat = Depends(prepare_chat)) -> AsyncIterator[ServerSentEvent]:
    async for event in prepared.service.chat_stream(user_id, request.thread_id, prepared.config, prepared.graph_input):
        yield event


@router.post("/resume", response_class=EventSourceResponse)
async def resume(request: ChatResumeRequest, user_id: CurrentUserId, prepared: PreparedChat = Depends(prepare_resume)) -> AsyncIterator[ServerSentEvent]:
    async for event in prepared.service.chat_stream(user_id, request.thread_id, prepared.config, prepared.graph_input):
        yield event


@router.post("/retry", response_class=EventSourceResponse)
async def retry(request: ChatThreadRequest, user_id: CurrentUserId, prepared: PreparedChat = Depends(prepare_retry)) -> AsyncIterator[ServerSentEvent]:
    async for event in prepared.service.chat_stream(user_id, request.thread_id, prepared.config, prepared.graph_input):
        yield event
