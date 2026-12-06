"""Promotional messages that partner bots show to their own users.

PREMORA never broadcasts ads itself. Partner bots fetch a rendered promo (text + photo URL + button
with a tracked deep link) and display it in their own welcome/menu messages.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Advertisement, ReferralCampaign, ReferralSource
from app.services.audit_service import AuditService
from app.services.errors import NotFoundError, ValidationError
from app.services.referral_service import build_deep_link

DEFAULT_TEMPLATES: dict[str, str] = {
    "en": (
        "💎 <b>Looking for Telegram Premium?</b>\n"
        "⭐ Need Telegram Stars?\n"
        "🎁 Discover exclusive Telegram Gifts!\n\n"
        "Everything in one place.\n"
        "👑 <b>PREMORA</b> — Premium Experience, Without Limits."
    ),
    "uz": (
        "💎 <b>Telegram Premium kerakmi?</b>\n"
        "⭐ Telegram Stars kerakmi?\n"
        "🎁 Eksklyuziv Telegram sovg'alarini kashf eting!\n\n"
        "Hammasi bir joyda.\n"
        "👑 <b>PREMORA</b> — Premium Experience, Without Limits."
    ),
    "ru": (
        "💎 <b>Нужен Telegram Premium?</b>\n"
        "⭐ Нужны Telegram Stars?\n"
        "🎁 Откройте эксклюзивные подарки Telegram!\n\n"
        "Всё в одном месте.\n"
        "👑 <b>PREMORA</b> — Premium Experience, Without Limits."
    ),
}
DEFAULT_BUTTONS = {"en": "🛍 Open PREMORA", "uz": "🛍 PREMORA'ni ochish", "ru": "🛍 Открыть PREMORA"}
MAX_AD_TEXT = 1024  # fits a photo caption


@dataclass(slots=True, frozen=True)
class PromoPayload:
    advertisement_id: int | None
    text: str
    photo_url: str | None
    button_text: str
    button_url: str
    deep_link: str

    def as_dict(self) -> dict[str, object]:
        return {
            "advertisement_id": self.advertisement_id,
            "text": self.text,
            "parse_mode": "HTML",
            "photo_url": self.photo_url,
            "button": {"text": self.button_text, "url": self.button_url},
            "deep_link": self.deep_link,
        }


def _validate_url(url: str | None) -> str | None:
    if not url:
        return None
    url = url.strip()
    if not url.startswith("https://") or len(url) > 512 or any(c.isspace() for c in url):
        raise ValidationError("url", i18n_key="admin.error.bad_url")
    return url


class AdvertisementService:
    def __init__(self, session: AsyncSession, bot_username: str) -> None:
        self.session = session
        self.bot_username = bot_username

    # --- partner rendering ------------------------------------------------------
    async def pick(self, source: ReferralSource | None, language: str | None) -> Advertisement | None:
        stmt = select(Advertisement).where(Advertisement.is_active.is_(True))
        if source is not None:
            stmt = stmt.where(or_(Advertisement.source_id == source.id, Advertisement.source_id.is_(None)))
        else:
            stmt = stmt.where(Advertisement.source_id.is_(None))
        if language:
            stmt = stmt.where(or_(Advertisement.language == language, Advertisement.language.is_(None)))
        ads = list((await self.session.execute(stmt)).scalars())
        if not ads:
            return None
        # Source-specific and language-specific ads win over generic ones.
        best = max((ad.source_id is not None) * 2 + (ad.language is not None) for ad in ads)
        pool = [ad for ad in ads if (ad.source_id is not None) * 2 + (ad.language is not None) == best]
        return random.choices(pool, weights=[ad.weight for ad in pool], k=1)[0]

    async def render(
        self, source: ReferralSource | None, language: str | None, *, count_impression: bool = True
    ) -> PromoPayload:
        lang = language if language in DEFAULT_TEMPLATES else "en"
        ad = await self.pick(source, language)
        campaign_code: str | None = None
        if ad is not None and ad.campaign_id is not None:
            campaign = await self.session.get(ReferralCampaign, ad.campaign_id)
            if campaign is not None and campaign.is_active and source and campaign.source_id == source.id:
                campaign_code = campaign.code
        deep_link = (
            build_deep_link(self.bot_username, source.code, campaign_code)
            if source is not None
            else f"https://t.me/{self.bot_username}"
        )
        if ad is None:
            return PromoPayload(
                None, DEFAULT_TEMPLATES[lang], None, DEFAULT_BUTTONS[lang], deep_link, deep_link
            )
        if count_impression:
            await self.session.execute(
                update(Advertisement)
                .where(Advertisement.id == ad.id)
                .values(impressions=Advertisement.impressions + 1)
            )
            await self.session.commit()
        return PromoPayload(
            ad.id, ad.text, ad.photo_url, ad.button_text, ad.button_url or deep_link, deep_link
        )

    # --- admin CRUD -------------------------------------------------------------------
    async def list(self) -> list[Advertisement]:
        stmt = select(Advertisement).order_by(Advertisement.id.desc()).limit(50)
        return list((await self.session.execute(stmt)).scalars())

    async def get(self, ad_id: int) -> Advertisement:
        ad = await self.session.get(Advertisement, ad_id)
        if ad is None:
            raise NotFoundError("advertisement")
        return ad

    async def create(
        self,
        *,
        name: str,
        text: str,
        source_id: int | None,
        button_text: str | None,
        photo_url: str | None,
        language: str | None,
        actor_id: int,
    ) -> Advertisement:
        text = text.strip()
        if not text or len(text) > MAX_AD_TEXT:
            raise ValidationError("text", i18n_key="admin.error.ad_text")
        ad = Advertisement(
            name=name.strip()[:64] or "Promo",
            text=text,
            source_id=source_id,
            button_text=(button_text or "🛍 Open PREMORA").strip()[:64],
            photo_url=_validate_url(photo_url),
            language=language if language in DEFAULT_TEMPLATES else None,
        )
        self.session.add(ad)
        await self.session.flush()
        AuditService(self.session).record(
            "ad.create",
            actor_id=actor_id,
            entity_type="advertisement",
            entity_id=ad.id,
            details={"name": ad.name, "source_id": source_id},
        )
        await self.session.commit()
        return ad

    async def update_text(self, ad_id: int, text: str, *, actor_id: int) -> Advertisement:
        ad = await self.get(ad_id)
        text = text.strip()
        if not text or len(text) > MAX_AD_TEXT:
            raise ValidationError("text", i18n_key="admin.error.ad_text")
        ad.text = text
        AuditService(self.session).record(
            "ad.update", actor_id=actor_id, entity_type="advertisement", entity_id=ad_id
        )
        await self.session.commit()
        return ad

    async def update_button(self, ad_id: int, button_text: str, *, actor_id: int) -> Advertisement:
        ad = await self.get(ad_id)
        ad.button_text = button_text.strip()[:64] or ad.button_text
        AuditService(self.session).record(
            "ad.update_button", actor_id=actor_id, entity_type="advertisement", entity_id=ad_id
        )
        await self.session.commit()
        return ad

    async def toggle(self, ad_id: int, *, actor_id: int) -> Advertisement:
        ad = await self.get(ad_id)
        ad.is_active = not ad.is_active
        AuditService(self.session).record(
            "ad.toggle",
            actor_id=actor_id,
            entity_type="advertisement",
            entity_id=ad_id,
            details={"is_active": ad.is_active},
        )
        await self.session.commit()
        return ad

    async def delete(self, ad_id: int, *, actor_id: int) -> None:
        ad = await self.get(ad_id)
        await self.session.delete(ad)
        AuditService(self.session).record(
            "ad.delete", actor_id=actor_id, entity_type="advertisement", entity_id=ad_id
        )
        await self.session.commit()
