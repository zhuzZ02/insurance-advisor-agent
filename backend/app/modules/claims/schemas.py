from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.modules.policies.schemas import InsurerClaimGuidance


class ClaimRecordData(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    policy_id: UUID
    claim_number: str = Field(min_length=1, max_length=120)
    claim_type: str = Field(min_length=1, max_length=100)
    status: Literal["received", "awaiting_materials", "under_review", "approved", "rejected", "paid", "closed"]
    status_note: str | None = None
    reported_at: AwareDatetime


class ClaimResponse(ClaimRecordData):
    model_config = ConfigDict(from_attributes=True)

    id: UUID


class ClaimGuide(InsurerClaimGuidance):
    policy_id: UUID
    product_id: int
    insurer: str
    clause_url: str
    source: Literal["insurer", "general"]
