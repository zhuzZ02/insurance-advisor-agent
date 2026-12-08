from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, CreateAtMixin


class PremiumRate(Base):
    __tablename__ = "premium_rates"

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), primary_key=True)
    variant: Mapped[str] = mapped_column(String(100), primary_key=True)
    age_min: Mapped[int] = mapped_column(Integer, primary_key=True)
    age_max: Mapped[int] = mapped_column(Integer)
    rate: Mapped[Decimal] = mapped_column(Numeric(14, 4))


class PremiumQuote(Base, CreateAtMixin):
    __tablename__ = "premium_quotes"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB)
    premium: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    sum_insured: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    payment_period: Mapped[str] = mapped_column(String(20))
    rate_source: Mapped[str] = mapped_column(String(300))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
