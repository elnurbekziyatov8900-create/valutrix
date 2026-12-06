from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import STARS_CURRENCY
from app.database.models.base import Base, TimestampMixin, enum_col
from app.database.models.enums import DeliveryMethod, OrderStatus, PaymentMethod

if TYPE_CHECKING:
    from app.database.models.payment import Payment
    from app.database.models.user import User


class Order(TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("total_amount >= 0", name="total_non_negative"),
        CheckConstraint("discount_amount >= 0", name="discount_non_negative"),
        Index("ix_orders_user_status", "user_id", "status"),
        Index("ix_orders_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    public_id: Mapped[str] = mapped_column(String(16), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="RESTRICT"), index=True)
    status: Mapped[OrderStatus] = mapped_column(
        enum_col(OrderStatus), default=OrderStatus.PENDING, server_default=OrderStatus.PENDING.value
    )
    payment_method: Mapped[PaymentMethod | None] = mapped_column(enum_col(PaymentMethod))
    currency: Mapped[str] = mapped_column(String(8), default=STARS_CURRENCY, server_default=STARS_CURRENCY)
    subtotal_amount: Mapped[int] = mapped_column(BigInteger)
    discount_amount: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    total_amount: Mapped[int] = mapped_column(BigInteger)

    discount_code_id: Mapped[int | None] = mapped_column(
        ForeignKey("discount_codes.id", ondelete="SET NULL"), index=True
    )
    referral_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("referral_sources.id", ondelete="SET NULL"), index=True
    )
    referral_campaign_id: Mapped[int | None] = mapped_column(
        ForeignKey("referral_campaigns.id", ondelete="SET NULL"), index=True
    )

    # Who receives the digital product. Defaults to the buyer.
    recipient_user_id: Mapped[int | None] = mapped_column(BigInteger)
    recipient_username: Mapped[str | None] = mapped_column(String(64))

    idempotency_key: Mapped[str | None] = mapped_column(String(64), unique=True)
    internal_note: Mapped[str | None] = mapped_column(Text)
    fulfillment_error: Mapped[str | None] = mapped_column(Text)
    fulfillment_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(lazy="raise")
    items: Mapped[list[OrderItem]] = relationship(
        back_populates="order", lazy="selectin", cascade="all, delete-orphan", order_by="OrderItem.id"
    )
    payments: Mapped[list[Payment]] = relationship(
        back_populates="order", lazy="raise", order_by="Payment.id"
    )

    @property
    def item(self) -> OrderItem:
        return self.items[0]


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("units > 0", name="units_positive"),
        CheckConstraint("unit_price >= 0", name="unit_price_non_negative"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), index=True)
    variant_id: Mapped[int | None] = mapped_column(
        ForeignKey("product_variants.id", ondelete="SET NULL"), index=True
    )
    # Snapshots: an order must stay readable even if the catalog changes later.
    product_name: Mapped[str] = mapped_column(String(128))
    variant_name: Mapped[str] = mapped_column(String(64))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    units: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    unit_price: Mapped[int] = mapped_column(BigInteger)
    total_price: Mapped[int] = mapped_column(BigInteger)
    delivery_method: Mapped[DeliveryMethod] = mapped_column(enum_col(DeliveryMethod))
    fulfillment_data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")

    order: Mapped[Order] = relationship(back_populates="items", lazy="raise")
