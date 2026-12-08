from uuid import UUID, uuid4

from sqlalchemy import BigInteger, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, CreateAtMixin, UpdateAtMixin


class HandoffRequest(Base, CreateAtMixin, UpdateAtMixin):
    __tablename__ = "handoff_requests"
    __table_args__ = (UniqueConstraint("thread_id", "message_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    thread_id: Mapped[UUID] = mapped_column()
    message_id: Mapped[str] = mapped_column(String(255))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="pending", server_default="pending")
