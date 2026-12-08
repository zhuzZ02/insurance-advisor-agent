from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ChatThreadRequest(BaseModel):
    thread_id: UUID


class ChatRequest(ChatThreadRequest):
    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(min_length=1, max_length=8000)


class ChatResumeRequest(ChatThreadRequest):
    interrupt_id: str = Field(min_length=1, max_length=128)
    decision: Literal["approve", "reject"]
