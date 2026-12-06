from __future__ import annotations

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.models.base import Base, CreatedAtMixin, TimestampMixin, enum_col
from app.database.models.enums import ReferralEventType


class ReferralSource(TimestampMixin, Base):
    """A traffic source, normally one of the owner's partner bots (``birthday``, ``ielts`` ...)."""

    __tablename__ = "referral_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(64))
    bot_username: Mapped[str | None] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    # Partner API key: only the SHA-256 hash is stored; the prefix helps admins identify it.
    api_key_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    api_key_prefix: Mapped[str | None] = mapped_column(String(16))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    campaigns: Mapped[list[ReferralCampaign]] = relationship(
        back_populates="source", lazy="raise", order_by="ReferralCampaign.id"
    )


class ReferralCampaign(TimestampMixin, Base):
    __tablename__ = "referral_campaigns"
    __table_args__ = (UniqueConstraint("source_id", "code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("referral_sources.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    source: Mapped[ReferralSource] = relationship(back_populates="campaigns", lazy="raise")


class ReferralEvent(CreatedAtMixin, Base):
    __tablename__ = "referral_events"
    __table_args__ = (Index("ix_referral_events_source_type", "source_id", "event_type"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), index=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("referral_sources.id", ondelete="SET NULL"))
    campaign_id: Mapped[int | None] = mapped_column(
        ForeignKey("referral_campaigns.id", ondelete="SET NULL"), index=True
    )
    event_type: Mapped[ReferralEventType] = mapped_column(enum_col(ReferralEventType))
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    amount: Mapped[int | None] = mapped_column(BigInteger)
    payload: Mapped[str | None] = mapped_column(String(64))
