from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.models.base import Base, CreatedAtMixin, TimestampMixin, enum_col, utcnow
from app.database.models.enums import SenderType, TicketStatus


class SupportTicket(TimestampMixin, Base):
    __tablename__ = "support_tickets"
    __table_args__ = (Index("ix_support_tickets_status_updated", "status", "updated_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), index=True)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"), index=True)
    subject: Mapped[str] = mapped_column(String(128))
    is_payment_issue: Mapped[bool] = mapped_column(default=False, server_default="false")
    status: Mapped[TicketStatus] = mapped_column(
        enum_col(TicketStatus), default=TicketStatus.OPEN, server_default=TicketStatus.OPEN.value
    )
    last_message_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    messages: Mapped[list[SupportMessage]] = relationship(
        back_populates="ticket", lazy="raise", order_by="SupportMessage.id", cascade="all, delete-orphan"
    )


class SupportMessage(CreatedAtMixin, Base):
    __tablename__ = "support_messages"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("support_tickets.id", ondelete="CASCADE"), index=True)
    sender_type: Mapped[SenderType] = mapped_column(enum_col(SenderType))
    sender_id: Mapped[int | None] = mapped_column(BigInteger)
    text: Mapped[str | None] = mapped_column(Text)
    file_id: Mapped[str | None] = mapped_column(String(256))
    file_type: Mapped[str | None] = mapped_column(String(16))

    ticket: Mapped[SupportTicket] = relationship(back_populates="messages", lazy="raise")
