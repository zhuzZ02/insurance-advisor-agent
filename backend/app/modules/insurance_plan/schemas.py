from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.product.schemas import ProductResponse


class InsurancePlanItemCreate(BaseModel):
    """保险方案项"""

    product_id: int = Field(gt=0, le=2**63 - 1)
    product_name: str | None = Field(default=None, description="候选产品名称，展示时以商城数据为准")
    category: str | None = Field(default=None, description="候选产品险种，展示时以商城数据为准")
    priority: int = Field(default=1, ge=1)
    recommendation_reason: str | None = None
    annual_premium_budget: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2, description="该产品的建议年缴预算"
    )


class InsurancePlanCreate(BaseModel):
    """保险方案"""

    model_config = ConfigDict(str_strip_whitespace=True)

    plan_name: str = Field(min_length=1, max_length=120)
    summary: str | None = None
    insured_profile: dict[str, Any] = Field(default_factory=dict)
    items: list[InsurancePlanItemCreate] = Field(min_length=1, max_length=20)


class InsurancePlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    plan_name: str
    summary: str | None
    insured_profile: dict[str, Any]
    annual_premium_budget: Decimal | None
    status: str
    created_at: datetime
    updated_at: datetime


class InsurancePlanItemResponse(BaseModel):
    id: UUID
    product: ProductResponse
    priority: int
    recommendation_reason: str | None
    annual_premium_budget: Decimal | None
    status: str


class InsurancePlanDetail(InsurancePlanResponse):
    items: list[InsurancePlanItemResponse]
