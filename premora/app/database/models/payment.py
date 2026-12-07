from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import SHOP_CURRENCY
from app.database.models.base import Base, CreatedAtMixin, TimestampMixin, enum_col
from app.database.models.enums import (
    ActorType,
    PaymentMethod,
    PaymentPurpose,
    PaymentStatus,
    TransactionType,
)

if TYPE_CHECKING:
    from app.database.models.order import Order


class Payment(TimestampMixin, Base):
    """One payment attempt. Only a verified ``successful_payment`` update moves it to SUCCEEDED."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        UniqueConstraint("provider", "provider_tx_id", name="uq_payments_provider_tx"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    public_id: Mapped[str] = mapped_column(String(24), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"), index=True)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"), index=True)
    purpose: Mapped[PaymentPurpose] = mapped_column(enum_col(PaymentPurpose))
    method: Mapped[PaymentMethod] = mapped_column(enum_col(PaymentMethod))
    status: Mapped[PaymentStatus] = mapped_column(
        enum_col(PaymentStatus),
        default=PaymentStatus.PENDING,
        server_default=PaymentStatus.PENDING.value,
        index=True,
    )
    amount: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(8), default=SHOP_CURRENCY, server_default=SHOP_CURRENCY)
    invoice_payload: Mapped[str | None] = mapped_column(String(128), unique=True)
    telegram_payment_charge_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    provider_payment_charge_id: Mapped[str | None] = mapped_column(String(255))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Wallet top-ups (card transfer / Payme / Click).
    provider: Mapped[str | None] = mapped_column(String(16))
    provider_tx_id: Mapped[str | None] = mapped_column(String(64))
    provider_data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    receipt_file_id: Mapped[str | None] = mapped_column(String(256))
    reviewed_by: Mapped[int | None] = mapped_column(BigInteger)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_reason: Mapped[str | None] = mapped_column(String(255))

    order: Mapped[Order | None] = relationship(back_populates="payments", lazy="raise")


class Transaction(CreatedAtMixin, Base):
    """Immutable money ledger. Every movement of money is recorded here."""

    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        Index("ix_transactions_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"), index=True)
    type: Mapped[TransactionType] = mapped_column(enum_col(TransactionType), index=True)
    amount: Mapped[int] = mapped_column(BigInteger)
    # Signed change of the internal wallet balance (0 when the wallet is not involved).
    wallet_delta: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    balance_after: Mapped[int | None] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(8), default=SHOP_CURRENCY, server_default=SHOP_CURRENCY)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"), index=True)
    payment_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"), index=True)
    actor_type: Mapped[ActorType] = mapped_column(enum_col(ActorType), default=ActorType.SYSTEM)
    actor_id: Mapped[int | None] = mapped_column(BigInteger)
    description: Mapped[str] = mapped_column(String(255), default="", server_default="")
