from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Money = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]


class QuoteParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    age: int = Field(ge=0, le=120, description="被保险人周岁")


class AccidentParameters(QuoteParameters):
    plan: str = Field(description="保障版本名称")


class MedicalParameters(QuoteParameters):
    has_social_insurance: bool = Field(description="是否有基本医保")


class HospitalParameters(MedicalParameters):
    plan: Literal[1, 2]
    deductible: Literal[0, 10000]
    family_size: int = Field(default=1, ge=1, description="家庭单投保人数")


class LifeParameters(QuoteParameters):
    sex: Literal["男", "女"]
    payment_years: int = Field(ge=0, le=30, description="交费年数，0 表示趸交")
    premium: Money = Field(description="年交或趸交保费，用于测算基本保额")


class CriticalParameters(QuoteParameters):
    sex: Literal["男", "女"]
    payment_years: int = Field(ge=0, le=30, description="交费年数，0 表示趸交")
    plan: int = Field(ge=1, description="费率表中的计划编号")
    sum_insured: Money = Field(description="基本保险金额")


class TermCriticalParameters(CriticalParameters):
    coverage_term: Literal["终身", "至70周岁"] = "终身"


class QuoteRequest(BaseModel):
    parameters: dict[str, Any]


class QuoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: int
    parameters: dict[str, Any]
    premium: Decimal
    sum_insured: Decimal | None
    payment_period: str
    rate_source: str
    expires_at: datetime


class PricingTemplateResponse(BaseModel):
    product_id: int
    rate_source: str
    parameters_schema: dict[str, Any]
    supported_plans: list[str] | None = None
    supported_payment_years: list[int] | None = None
    scope: str
