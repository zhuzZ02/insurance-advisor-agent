from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

PolicyStatus = Literal["pending_effective", "active", "expired", "terminated"]


class InsurerClaimGuidance(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    form_url: HttpUrl | None = None
    contact: str | None = Field(default=None, max_length=300)
    materials: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)


class PolicyRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    policy_number: str = Field(min_length=1, max_length=120)
    coverage_start: date
    coverage_end: date | None = None
    status: PolicyStatus
    claim_guidance: InsurerClaimGuidance | None = None

    @model_validator(mode="after")
    def check_coverage_dates(self):
        if self.coverage_end is not None and self.coverage_end < self.coverage_start:
            raise ValueError("保障结束日期须不早于开始日期")
        return self


class OrderResultRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    order_id: UUID
    insurer_reference: str = Field(min_length=1, max_length=120)
    status: Literal["processing", "issued", "rejected"]
    policy: PolicyRecord | None = None

    @model_validator(mode="after")
    def check_policy(self):
        if (self.status == "issued") != (self.policy is not None):
            raise ValueError("出单结果须包含保单信息")
        return self


class PolicyResponse(PolicyRecord):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID
    product_id: int
    product_name: str
    insurer: str
    insured_name: str
