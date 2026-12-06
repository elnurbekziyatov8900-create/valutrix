from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.models.base import Base, TimestampMixin, utcnow

if TYPE_CHECKING:
    from app.database.models.referral import ReferralCampaign, ReferralSource


class User(TimestampMixin, Base):
    """A Telegram user. ``user_id`` is the Telegram user id."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("balance >= 0", name="balance_non_negative"),
        CheckConstraint("total_spent >= 0", name="total_spent_non_negative"),
    )

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    username: Mapped[str | None] = mapped_column(String(64), index=True)
    first_name: Mapped[str] = mapped_column(String(128), default="", server_default="")
    last_name: Mapped[str | None] = mapped_column(String(128))
    language_code: Mapped[str] = mapped_column(String(8), default="en", server_default="en")

    referral_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("referral_sources.id", ondelete="SET NULL"), index=True
    )
    referral_campaign_id: Mapped[int | None] = mapped_column(
        ForeignKey("referral_campaigns.id", ondelete="SET NULL"), index=True
    )
    referral_payload: Mapped[str | None] = mapped_column(String(64))

    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    total_orders: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    total_spent: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    balance: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")

    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    has_blocked_bot: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    referral_source: Mapped[ReferralSource | None] = relationship(lazy="raise")
    referral_campaign: Mapped[ReferralCampaign | None] = relationship(lazy="raise")

    @property
    def display_name(self) -> str:
        if self.username:
            return f"@{self.username}"
        return self.first_name or str(self.user_id)
