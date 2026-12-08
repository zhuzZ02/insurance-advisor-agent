from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, CreateAtMixin, UpdateAtMixin


class InsuranceOrder(Base, CreateAtMixin, UpdateAtMixin):
    __tablename__ = "insurance_orders"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    quote_id: Mapped[UUID] = mapped_column(ForeignKey("premium_quotes.id"), unique=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    plan_item_id: Mapped[UUID | None] = mapped_column(ForeignKey("insurance_plan_items.id"), index=True)
    insured_name: Mapped[str] = mapped_column(String(120))
    premium: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    status: Mapped[str] = mapped_column(String(30), default="draft", server_default="draft")
    insurer_reference: Mapped[str | None] = mapped_column(String(120))
