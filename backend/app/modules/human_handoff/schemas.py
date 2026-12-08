from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

HandoffStatus = Literal["pending", "in_progress", "resolved"]


class HandoffResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    thread_id: UUID
    message: str
    status: HandoffStatus
    created_at: datetime
    updated_at: datetime
