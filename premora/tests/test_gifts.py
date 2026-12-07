"""Telegram gifts: catalog sync from getAvailableGifts, pricing, pictures and automatic delivery."""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import Dispatcher
from aiogram.methods import AnswerCallbackQuery, GetAvailableGifts, GetFile, SendGift
from aiogram.types import CallbackQuery, Chat, Gift, Gifts, Message, PhotoSize, Sticker, Update
from aiogram.types import User as TgUser
from sqlalchemy import select

from app.database.models import DeliveryMethod, OrderStatus, ProductVariant
from app.fulfillment.telegram import TelegramGiftProvider
from app.services.catalog_sync import gift_price, refresh_catalog, sync_gifts
from app.services.container import AppContext, Services
from tests.conftest import ADMIN_ID, ApiClient, RecordingSession, make_product, register

BUYER = 1001
# The test settings use the defaults: 250 so'm per Star and a 15% markup.
TEDDY_PRICE = 4400  # 15 Stars * 250 * 1.15 = 4312.5, rounded up to whole hundreds


def gift(
    gift_id: str,
    stars: int,
    emoji: str = "🧸",
    *,
    thumb: bool = True,
    remaining: int | None = None,
    premium: bool = False,
    personal_remaining: int | None = None,
) -> Gift:
    sticker = Sticker(
        file_id=f"st-{gift_id}",
        file_unique_id=f"ust-{gift_id}",
        type="regular",
        width=512,
        height=512,
        is_animated=True,
        is_video=False,
        emoji=emoji,
        thumbnail=PhotoSize(file_id=f"th-{gift_id}", file_unique_id=f"uth-{gift_id}", width=128, height=128)
        if thumb
        else None,
    )
    return Gift(
        id=gift_id,
        sticker=sticker,
        star_count=stars,
        total_count=None if remaining is None else 1000,
        remaining_count=remaining,
        is_premium=premium or None,
        personal_total_count=None if personal_remaining is None else 1,
        personal_remaining_count=personal_remaining,
    )


def offer(bot_session: RecordingSession, *gifts: Gift) -> None:
    bot_session.available_gifts = Gifts(gifts=list(gifts))


async def variants(services: Services) -> dict[str, ProductVariant]:
    rows = (
        await services.session.execute(select(ProductVariant).execution_options(populate_existing=True))
    ).scalars()
    return {str(v.fulfillment_data.get("gift_id")): v for v in rows if v.fulfillment_data.get("gift_id")}


def calls(bot_session: RecordingSession, kind: type) -> list:  # type: ignore[type-arg]
    return [m for m in bot_session.requests if isinstance(m, kind)]


# --- pricing ---------------------------------------------------------------------------------------
def test_gift_price_converts_stars_to_som_and_rounds_up() -> None:
    assert gift_price(15, star_price=250, markup_percent=15) == TEDDY_PRICE
    assert gift_price(100, star_price=250, markup_percent=0) == 25_000
    assert gift_price(1, star_price=250, markup_percent=0) == 300


# --- sync ------------------------------------------------------------------------------------------
async def test_admin_sync_creates_priced_gifts_with_pictures(
    services: Services, bot_session: RecordingSession
) -> None:
    offer(bot_session, gift("g-teddy", 15), gift("g-rose", 25, "🌹", thumb=False))

    result = await sync_gifts(services, actor_id=ADMIN_ID, create_product=True)

    assert result is not None and len(result.created) == 2
    found = await variants(services)
    assert found["g-teddy"].price == TEDDY_PRICE
    assert found["g-teddy"].name == "🧸 15⭐"
    assert found["g-teddy"].fulfillment_data["star_count"] == 15
    assert found["g-teddy"].fulfillment_data["thumb_file_id"] == "th-g-teddy"
    assert "thumb_file_id" not in found["g-rose"].fulfillment_data


async def test_sync_hides_gifts_the_bot_cannot_send(
    services: Services, bot_session: RecordingSession
) -> None:
    offer(bot_session, gift("g-teddy", 15), gift("g-tree", 50, "🎄", remaining=10))
    await sync_gifts(services, actor_id=ADMIN_ID, create_product=True)

    offer(
        bot_session,
        gift("g-teddy", 15),
        gift("g-tree", 50, "🎄", remaining=0),  # sold out
        gift("g-crown", 100, "👑", premium=True),  # only Premium users can send it
        gift("g-cake", 50, "🎂", personal_remaining=0),  # this sender's limit is used up
    )
    await sync_gifts(services, actor_id=ADMIN_ID, create_product=True)

    found = await variants(services)
    assert set(found) == {"g-teddy", "g-tree"}
    assert found["g-teddy"].is_active
    assert not found["g-tree"].is_active


async def test_sync_lifts_a_price_below_cost_and_keeps_a_higher_one(
    services: Services, bot_session: RecordingSession
) -> None:
    offer(bot_session, gift("g-teddy", 15), gift("g-rose", 25, "🌹"))
    await sync_gifts(services, actor_id=ADMIN_ID, create_product=True)
    found = await variants(services)
    found["g-teddy"].price = 18  # what the old sync used to charge
    found["g-rose"].price = 99_000  # an admin's own higher price
    await services.session.commit()

    await sync_gifts(services, actor_id=ADMIN_ID, create_product=True)

    found = await variants(services)
    assert found["g-teddy"].price == TEDDY_PRICE
    assert found["g-rose"].price == 99_000


# --- automatic refresh -----------------------------------------------------------------------------
async def test_refresh_waits_until_an_admin_turns_gifts_on(
    ctx: AppContext, bot_session: RecordingSession
) -> None:
    offer(bot_session, gift("g-teddy", 15))

    await refresh_catalog(ctx)

    assert calls(bot_session, GetAvailableGifts) == []


async def test_refresh_announces_new_gifts_to_admins_once(
    ctx: AppContext, services: Services, bot_session: RecordingSession
) -> None:
    offer(bot_session, gift("g-teddy", 15))
    await sync_gifts(services, actor_id=ADMIN_ID, create_product=True)
    offer(bot_session, gift("g-teddy", 15), gift("g-tree", 50, "🎄"))

    await refresh_catalog(ctx)
    await refresh_catalog(ctx)

    announcements = [t for t in bot_session.sent_texts() if "🎄" in (t or "")]
    assert len(announcements) == 1
    assert "14 400 so'm" in announcements[0]
    assert (await variants(services))["g-tree"].is_active


# --- Mini App --------------------------------------------------------------------------------------
async def test_catalog_gives_gift_variants_a_picture(
    api: ApiClient, services: Services, bot_session: RecordingSession
) -> None:
    await make_product(
        services,
        category="premium",
        delivery=DeliveryMethod.TELEGRAM_PREMIUM_GIFT,
        fulfillment_data={"month_count": 3},
    )
    offer(bot_session, gift("g-teddy", 15))
    await sync_gifts(services, actor_id=ADMIN_ID, create_product=True)
    teddy = (await variants(services))["g-teddy"]

    r = await api.login(BUYER).get("/api/app/catalog")

    body = await r.json()
    by_slug = {c["slug"]: c for c in body["categories"]}
    gift_variant = by_slug["gifts"]["products"][0]["variants"][0]
    assert gift_variant["image"] == f"/api/app/gifts/{teddy.id}/image"
    assert by_slug["premium"]["products"][0]["variants"][0]["image"] is None


async def test_gift_picture_is_served_and_cached(
    api: ApiClient, services: Services, bot_session: RecordingSession
) -> None:
    offer(bot_session, gift("g-teddy", 15))
    bot_session.files["th-g-teddy"] = b"RIFF-webp-bytes"
    await sync_gifts(services, actor_id=ADMIN_ID, create_product=True)
    teddy = (await variants(services))["g-teddy"]

    first = await api.client.get(f"/api/app/gifts/{teddy.id}/image")
    second = await api.client.get(f"/api/app/gifts/{teddy.id}/image")

    assert first.status == 200 and second.status == 200
    assert await first.read() == b"RIFF-webp-bytes"
    assert first.headers["Content-Type"] == "image/webp"
    assert len(calls(bot_session, GetFile)) == 1


async def test_gift_picture_is_not_found_for_other_variants(api: ApiClient, services: Services) -> None:
    _, premium = await make_product(
        services,
        category="premium",
        delivery=DeliveryMethod.TELEGRAM_PREMIUM_GIFT,
        fulfillment_data={"month_count": 3},
    )

    r = await api.client.get(f"/api/app/gifts/{premium.id}/image")

    assert r.status == 404


# --- delivery --------------------------------------------------------------------------------------
async def test_paid_gift_is_sent_by_the_bot(
    ctx: AppContext, services: Services, bot_session: RecordingSession
) -> None:
    ctx.registry.register(TelegramGiftProvider(ctx.bot))
    await services.config.set("auto_fulfillment", True, actor_id=None)
    await register(services, BUYER)
    await services.wallet.adjust(BUYER, 50_000, reason="test funds", actor_id=ADMIN_ID)
    offer(bot_session, gift("g-teddy", 15))
    await sync_gifts(services, actor_id=ADMIN_ID, create_product=True)
    teddy = (await variants(services))["g-teddy"]
    bot_session.star_balance = 100

    order = await services.purchase.buy(
        BUYER, teddy.id, recipient_username=None, promo_code=None, idempotency_key="gift-teddy-1"
    )
    user = await services.users.get(BUYER)
    await services.checkout.run_fulfillment(order, user, auto_enabled=True)

    sent = calls(bot_session, SendGift)
    assert len(sent) == 1 and sent[0].gift_id == "g-teddy" and sent[0].user_id == BUYER
    await services.session.refresh(order)
    assert order.status is OrderStatus.DELIVERED


# --- admin panel -----------------------------------------------------------------------------------
async def test_admin_button_puts_gifts_on_sale_at_a_real_price(
    ctx: AppContext, services: Services, bot_session: RecordingSession, dispatcher: Dispatcher
) -> None:
    from app.keyboards.admin import cb

    offer(bot_session, gift("g-teddy", 15))
    user = TgUser(id=ADMIN_ID, is_bot=False, first_name="Boss", language_code="en")
    msg = Message(message_id=70, date=datetime.now(UTC), chat=Chat(id=ADMIN_ID, type="private"), text="📦")
    update = Update(
        update_id=70,
        callback_query=CallbackQuery(
            id="cq-g", from_user=user, chat_instance="ci", message=msg, data=cb("products", "syncgifts")
        ),
    )

    await dispatcher.feed_update(ctx.bot, update)

    answers = calls(bot_session, AnswerCallbackQuery)
    assert answers and "1 new" in (answers[0].text or "")
    assert (await variants(services))["g-teddy"].price == TEDDY_PRICE
