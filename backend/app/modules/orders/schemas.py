from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

OrderStatus = Literal["draft", "submitted", "processing", "issued", "rejected", "cancelled"]


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    quote_id: UUID
    plan_item_id: UUID | None = None
    insured_name: str = Field(min_length=1, max_length=120)


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    quote_id: UUID
    product_id: int
    plan_item_id: UUID | None
    insured_name: str
    premium: Decimal
    status: OrderStatus
    insurer_reference: str | None
    created_at: datetime
    updated_at: datetime
