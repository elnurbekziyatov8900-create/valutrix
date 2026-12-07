from __future__ import annotations

from sqlalchemy import select

from app.database.models import ReferralEvent, ReferralEventType, User
from app.services.container import Services
from app.services.referral_service import build_deep_link, parse_start_payload, sanitize_payload
from app.services.user_service import pick_language
from tests.conftest import ADMIN_ID, register, tg_user


def test_parse_start_payload() -> None:
    assert parse_start_payload("source_birthday").source_code == "birthday"  # type: ignore[union-attr]
    parsed = parse_start_payload("source_ielts_ny2027")
    assert parsed is not None and parsed.source_code == "ielts" and parsed.campaign_code == "ny2027"
    assert parse_start_payload("SOURCE_Grandmaster").source_code == "grandmaster"  # type: ignore[union-attr]
    for bad in (None, "", "hello", "source_", "source_a_b_c", "source_<script>", "source_" + "x" * 40):
        assert parse_start_payload(bad) is None
    assert sanitize_payload("<b>evil</b>") == "bevilb"
    assert build_deep_link("premora_bot", "ielts", "ny") == "https://t.me/premora_bot?start=source_ielts_ny"


def test_pick_language() -> None:
    assert pick_language("uz") == "uz"
    assert pick_language("ru-RU") == "ru"
    assert pick_language("de") == "en"
    assert pick_language(None, "uz") == "uz"


async def test_registration_is_idempotent(services: Services) -> None:
    first = await services.users.get_or_create(tg_user(1, lang="uz"))
    await services.session.commit()
    second = await services.users.get_or_create(tg_user(1, lang="uz"))
    assert first.is_new and not second.is_new
    assert first.user.language_code == "uz"
    count = len((await services.session.execute(select(User))).scalars().all())
    assert count == 1


async def test_first_touch_attribution_is_never_overwritten(services: Services) -> None:
    birthday = await services.referrals.create_source("birthday", "Birthday bot", None, actor_id=ADMIN_ID)
    ielts = await services.referrals.create_source("ielts", "IELTS bot", None, actor_id=ADMIN_ID)

    result = await services.users.get_or_create(tg_user(5))
    await services.referrals.attribute(result.user, is_new=result.is_new, payload="source_birthday")
    await services.session.commit()

    again = await services.users.get_or_create(tg_user(5))
    await services.referrals.attribute(again.user, is_new=again.is_new, payload="source_ielts")
    await services.session.commit()

    user = await services.users.get(5)
    assert user.referral_source_id == birthday.id
    events = (
        (await services.session.execute(select(ReferralEvent).order_by(ReferralEvent.id))).scalars().all()
    )
    assert [(e.source_id, e.event_type) for e in events] == [
        (birthday.id, ReferralEventType.REGISTERED),
        (ielts.id, ReferralEventType.REVISIT),
    ]


async def test_campaign_and_unknown_source(services: Services) -> None:
    source = await services.referrals.create_source("grandmaster", "Grandmaster", None, actor_id=ADMIN_ID)
    campaign = await services.referrals.create_campaign(source.id, "spring", "Spring", actor_id=ADMIN_ID)

    r1 = await services.users.get_or_create(tg_user(10))
    await services.referrals.attribute(r1.user, is_new=True, payload="source_grandmaster_spring")
    r2 = await services.users.get_or_create(tg_user(11))
    await services.referrals.attribute(r2.user, is_new=True, payload="source_nobody")
    await services.session.commit()

    assert r1.user.referral_campaign_id == campaign.id
    assert r2.user.referral_source_id is None and r2.user.referral_payload == "source_nobody"
    unknown = (
        (
            await services.session.execute(
                select(ReferralEvent).where(ReferralEvent.event_type == ReferralEventType.UNKNOWN_SOURCE)
            )
        )
        .scalars()
        .all()
    )
    assert len(unknown) == 1


async def test_disabled_source_is_not_attributed(services: Services) -> None:
    source = await services.referrals.create_source("ziyo", "Ziyo", None, actor_id=ADMIN_ID)
    await services.referrals.toggle_source(source.id, actor_id=ADMIN_ID)
    user = await register(services, 20)
    await services.referrals.attribute(user, is_new=True, payload="source_ziyo")
    assert user.referral_source_id is None


async def test_api_key_rotation_and_auth(services: Services) -> None:
    source = await services.referrals.create_source("birthday", "Birthday", None, actor_id=ADMIN_ID)
    key = await services.referrals.rotate_api_key(source.id, actor_id=ADMIN_ID)
    assert key.startswith("pk_") and source.api_key_hash and key not in source.api_key_hash
    assert (await services.referrals.authenticate(key)).id == source.id  # type: ignore[union-attr]
    assert await services.referrals.authenticate("pk_wrong") is None
    assert await services.referrals.authenticate("") is None
    new_key = await services.referrals.rotate_api_key(source.id, actor_id=ADMIN_ID)
    assert await services.referrals.authenticate(key) is None
    assert await services.referrals.authenticate(new_key) is not None
