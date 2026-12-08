from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ChatThreadCreate(BaseModel):
    """创建会话请求"""

    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(default="新会话", min_length=1, max_length=200)


class ChatThreadResponse(BaseModel):
    """会话响应"""

    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime

class ChatMessageResponse(BaseModel):
    """历史消息"""

    role: Literal["user", "assistant"]
    content: str
    id: str | None = None
    sources: list[dict[str, Any]] = Field(default_factory=list)


class ChatInterruptResponse(BaseModel):
    interrupt_id: str
    data: dict[str, Any]


class ChatHistoryResponse(BaseModel):
    """会话历史响应"""

    thread_id: UUID
    messages: list[ChatMessageResponse]
    pending_interrupts: list[ChatInterruptResponse] = Field(default_factory=list)
