from datetime import date
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, Date, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, CreateAtMixin, UpdateAtMixin


class InsurancePolicy(Base, CreateAtMixin, UpdateAtMixin):
    __tablename__ = "insurance_policies"
    __table_args__ = (UniqueConstraint("insurer", "policy_number"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    order_id: Mapped[UUID] = mapped_column(ForeignKey("insurance_orders.id"), unique=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[str] = mapped_column(String(200))
    insurer: Mapped[str] = mapped_column(String(120))
    policy_number: Mapped[str] = mapped_column(String(120))
    insured_name: Mapped[str] = mapped_column(String(120))
    coverage_start: Mapped[date] = mapped_column(Date)
    coverage_end: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(30))
    claim_guidance: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
