"""Deep-link referral attribution (first touch wins) and partner-source management."""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import (
    Order,
    ReferralCampaign,
    ReferralEvent,
    ReferralEventType,
    ReferralSource,
    User,
)
from app.database.repositories import ReferralRepository, SourceStats
from app.services.audit_service import AuditService
from app.services.errors import NotFoundError, ValidationError
from app.utils.ids import hash_api_key, new_api_key
from app.utils.text import is_valid_code, normalize_username

START_PREFIX = "source_"
# source_<source>[_<campaign>] ; codes never contain "_" so the split is unambiguous.
_PAYLOAD_RE = re.compile(r"^source_([a-z0-9][a-z0-9-]{0,23})(?:_([a-z0-9][a-z0-9-]{0,23}))?$")
_SAFE_PAYLOAD_RE = re.compile(r"[^A-Za-z0-9_-]")


@dataclass(slots=True, frozen=True)
class ParsedReferral:
    source_code: str
    campaign_code: str | None = None


def parse_start_payload(payload: str | None) -> ParsedReferral | None:
    if not payload:
        return None
    match = _PAYLOAD_RE.match(payload.strip().lower())
    if not match:
        return None
    return ParsedReferral(match.group(1), match.group(2))


def sanitize_payload(payload: str | None) -> str | None:
    if not payload:
        return None
    return _SAFE_PAYLOAD_RE.sub("", payload)[:64] or None


def build_start_param(source_code: str, campaign_code: str | None = None) -> str:
    return f"{START_PREFIX}{source_code}" + (f"_{campaign_code}" if campaign_code else "")


def build_deep_link(bot_username: str, source_code: str, campaign_code: str | None = None) -> str:
    return f"https://t.me/{bot_username}?start={build_start_param(source_code, campaign_code)}"


class ReferralService:
    def __init__(self, session: AsyncSession, bot_username: str) -> None:
        self.session = session
        self.repo = ReferralRepository(session)
        self.bot_username = bot_username

    # --- attribution -------------------------------------------------------
    async def attribute(self, user: User, *, is_new: bool, payload: str | None) -> ReferralSource | None:
        """Attach a referral to ``user``.

        * New users get the source/campaign from the deep link (first touch).
        * Existing users are never re-attributed; their visit is only logged as REVISIT.
        """
        if not payload:
            return None
        parsed = parse_start_payload(payload)
        source = await self.repo.get_source_by_code(parsed.source_code) if parsed else None
        if source is not None and not source.is_active:
            source = None
        campaign: ReferralCampaign | None = None
        if source is not None and parsed and parsed.campaign_code:
            campaign = await self.repo.get_campaign(source.id, parsed.campaign_code)
            if campaign is not None and not campaign.is_active:
                campaign = None

        safe_payload = sanitize_payload(payload)
        if source is None:
            if is_new:
                user.referral_payload = safe_payload
                self.session.add(
                    ReferralEvent(
                        user_id=user.user_id,
                        event_type=ReferralEventType.UNKNOWN_SOURCE,
                        payload=safe_payload,
                    )
                )
            return None

        if is_new and user.referral_source_id is None:
            user.referral_source_id = source.id
            user.referral_campaign_id = campaign.id if campaign else None
            user.referral_payload = safe_payload
            event_type = ReferralEventType.REGISTERED
        else:
            event_type = ReferralEventType.REVISIT
        self.session.add(
            ReferralEvent(
                user_id=user.user_id,
                source_id=source.id,
                campaign_id=campaign.id if campaign else None,
                event_type=event_type,
                payload=safe_payload,
            )
        )
        return source

    def record_purchase(self, order: Order) -> None:
        if order.referral_source_id is None:
            return
        self.session.add(
            ReferralEvent(
                user_id=order.user_id,
                source_id=order.referral_source_id,
                campaign_id=order.referral_campaign_id,
                event_type=ReferralEventType.PURCHASE,
                order_id=order.id,
                amount=order.total_amount,
            )
        )

    # --- links & stats -----------------------------------------------------
    def deep_link(self, source_code: str, campaign_code: str | None = None) -> str:
        return build_deep_link(self.bot_username, source_code, campaign_code)

    async def stats(self) -> list[SourceStats]:
        return await self.repo.source_stats()

    # --- administration ------------------------------------------------------
    async def list_sources(self) -> list[ReferralSource]:
        return await self.repo.list_sources()

    async def get_source(self, source_id: int) -> ReferralSource:
        source = await self.repo.get_source(source_id)
        if source is None:
            raise NotFoundError("source")
        return source

    async def create_source(
        self, code: str, name: str, bot_username: str | None, *, actor_id: int
    ) -> ReferralSource:
        code = code.strip().lower()
        if not is_valid_code(code):
            raise ValidationError("bad code", i18n_key="admin.error.bad_code")
        if await self.repo.get_source_by_code(code):
            raise ValidationError("exists", i18n_key="admin.error.code_exists")
        bot = normalize_username(bot_username) if bot_username else None
        source = ReferralSource(code=code, name=name.strip()[:64] or code, bot_username=bot)
        self.session.add(source)
        await self.session.flush()
        AuditService(self.session).record(
            "referral.source.create",
            actor_id=actor_id,
            entity_type="referral_source",
            entity_id=source.id,
            details={"code": code},
        )
        await self.session.commit()
        return source

    async def create_campaign(
        self, source_id: int, code: str, name: str, *, actor_id: int
    ) -> ReferralCampaign:
        source = await self.get_source(source_id)
        code = code.strip().lower()
        if not is_valid_code(code):
            raise ValidationError("bad code", i18n_key="admin.error.bad_code")
        if await self.repo.get_campaign(source.id, code):
            raise ValidationError("exists", i18n_key="admin.error.code_exists")
        campaign = ReferralCampaign(source_id=source.id, code=code, name=name.strip()[:64] or code)
        self.session.add(campaign)
        await self.session.flush()
        AuditService(self.session).record(
            "referral.campaign.create",
            actor_id=actor_id,
            entity_type="referral_campaign",
            entity_id=campaign.id,
            details={"source": source.code, "code": code},
        )
        await self.session.commit()
        return campaign

    async def toggle_source(self, source_id: int, *, actor_id: int) -> ReferralSource:
        source = await self.get_source(source_id)
        source.is_active = not source.is_active
        AuditService(self.session).record(
            "referral.source.toggle",
            actor_id=actor_id,
            entity_type="referral_source",
            entity_id=source.id,
            details={"is_active": source.is_active},
        )
        await self.session.commit()
        return source

    async def rotate_api_key(self, source_id: int, *, actor_id: int) -> str:
        """Generate a new partner API key. The plain key is returned once and never stored."""
        source = await self.get_source(source_id)
        key = new_api_key()
        source.api_key_hash = hash_api_key(key)
        source.api_key_prefix = key[:10]
        AuditService(self.session).record(
            "referral.source.api_key_rotate",
            actor_id=actor_id,
            entity_type="referral_source",
            entity_id=source.id,
            details={"prefix": source.api_key_prefix},
        )
        await self.session.commit()
        return key

    async def authenticate(self, api_key: str) -> ReferralSource | None:
        if not api_key or len(api_key) > 128:
            return None
        return await self.repo.get_source_by_key_hash(hash_api_key(api_key))
