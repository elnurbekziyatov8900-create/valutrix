from __future__ import annotations

from sqlalchemy import BigInteger, Boolean, CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.models.base import Base, TimestampMixin


class Advertisement(TimestampMixin, Base):
    """A reusable promotional message that partner bots display to *their own* users.

    ``source_id``/``campaign_id`` = NULL means the ad is a global default usable by every source.
    Photos are referenced by public URL because Telegram ``file_id`` values are bot-specific.
    """

    __tablename__ = "advertisements"
    __table_args__ = (CheckConstraint("weight > 0", name="weight_positive"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("referral_sources.id", ondelete="CASCADE"), index=True
    )
    campaign_id: Mapped[int | None] = mapped_column(ForeignKey("referral_campaigns.id", ondelete="SET NULL"))
    language: Mapped[str | None] = mapped_column(String(8))  # None = any language
    text: Mapped[str] = mapped_column(Text)  # Telegram HTML
    photo_url: Mapped[str | None] = mapped_column(String(512))
    button_text: Mapped[str] = mapped_column(String(64), default="🛍 Open PREMORA")
    button_url: Mapped[str | None] = mapped_column(String(512))  # override; default = tracked deep link
    weight: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", index=True)
    impressions: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
