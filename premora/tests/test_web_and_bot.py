"""Partner HTTP API and an end-to-end /start through the real aiogram dispatcher."""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import Dispatcher
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from aiogram.types import CallbackQuery, Chat, Message, Update
from aiogram.types import User as TgUser
from aiohttp.test_utils import TestClient, TestServer

from app.services.container import AppContext, Services
from app.web.server import build_web_app
from tests.conftest import ADMIN_ID, RecordingSession


# --- partner API ----------------------------------------------------------------------------------
async def test_partner_api(ctx: AppContext, services: Services) -> None:
    source = await services.referrals.create_source("birthday", "Birthday", None, actor_id=ADMIN_ID)
    await services.referrals.create_campaign(source.id, "ny", "New year", actor_id=ADMIN_ID)
    key = await services.referrals.rotate_api_key(source.id, actor_id=ADMIN_ID)

    async with TestClient(TestServer(build_web_app(ctx))) as client:
        assert (await client.get("/health")).status == 200
        assert (await client.get("/ready")).status == 200

        assert (await client.get("/api/v1/promo")).status == 401
        assert (await client.get("/api/v1/promo", headers={"X-Premora-Key": "pk_bad"})).status == 401

        resp = await client.get("/api/v1/promo?lang=uz", headers={"X-Premora-Key": key})
        assert resp.status == 200
        data = await resp.json()
        assert data["deep_link"] == "https://t.me/premora_test_bot?start=source_birthday"
        assert data["button"]["url"].startswith("https://t.me/")
        assert "PREMORA" in data["text"]

        resp = await client.get("/api/v1/link?campaign=ny", headers={"X-Premora-Key": key})
        assert (await resp.json())["deep_link"].endswith("start=source_birthday_ny")
        assert (await client.get("/api/v1/link?campaign=nope", headers={"X-Premora-Key": key})).status == 404
        assert (await client.get("/api/v1/link?campaign=<x>", headers={"X-Premora-Key": key})).status == 400


async def test_partner_api_serves_admin_ads(ctx: AppContext, services: Services) -> None:
    source = await services.referrals.create_source("ielts", "IELTS", None, actor_id=ADMIN_ID)
    key = await services.referrals.rotate_api_key(source.id, actor_id=ADMIN_ID)
    await services.ads.create(
        name="IELTS promo",
        text="<b>Exam done?</b> Treat yourself 👑",
        source_id=source.id,
        button_text="Open",
        photo_url=None,
        language=None,
        actor_id=ADMIN_ID,
    )
    async with TestClient(TestServer(build_web_app(ctx))) as client:
        data = await (await client.get("/api/v1/promo", headers={"X-Premora-Key": key})).json()
    assert data["text"].startswith("<b>Exam done?</b>")
    assert data["button"] == {"text": "Open", "url": "https://t.me/premora_test_bot?start=source_ielts"}


# --- dispatcher end-to-end --------------------------------------------------------------------------
def _start_update(user_id: int, payload: str | None, update_id: int = 1) -> Update:
    text = "/start" + (f" {payload}" if payload else "")
    user = TgUser(id=user_id, is_bot=False, first_name="Zarina", username="zarina", language_code="uz")
    return Update(
        update_id=update_id,
        message=Message(
            message_id=update_id,
            date=datetime.now(UTC),
            chat=Chat(id=user_id, type="private"),
            from_user=user,
            text=text,
        ),
    )


async def test_start_with_referral_through_dispatcher(
    ctx: AppContext, bot_session: RecordingSession, dispatcher: Dispatcher
) -> None:
    async with ctx.session_factory() as session:
        await Services(session, ctx).referrals.create_source("grandmaster", "GM", None, actor_id=ADMIN_ID)

    dp = dispatcher
    await dp.feed_update(ctx.bot, _start_update(777, "source_grandmaster"))

    async with ctx.session_factory() as session:
        services = Services(session, ctx)
        user = await services.users.get(777)
        source = await services.referrals.repo.get_source_by_code("grandmaster")
        assert user.language_code == "uz"
        assert source is not None and user.referral_source_id == source.id

    sent = [m for m in bot_session.requests if isinstance(m, SendMessage)]
    assert sent, "the bot must answer /start"
    assert any("PREMORA" in (m.text or "") for m in sent)


async def test_catalog_navigation_callback(
    ctx: AppContext, bot_session: RecordingSession, dispatcher: Dispatcher
) -> None:
    from app.keyboards.callbacks import NavCB

    dp = dispatcher
    await dp.feed_update(ctx.bot, _start_update(778, None))
    user = TgUser(id=778, is_bot=False, first_name="Zarina", language_code="en")
    msg = Message(
        message_id=50, date=datetime.now(UTC), chat=Chat(id=778, type="private"), from_user=user, text="menu"
    )
    update = Update(
        update_id=2,
        callback_query=CallbackQuery(
            id="cb1", from_user=user, chat_instance="ci", message=msg, data=NavCB(action="all").pack()
        ),
    )
    await dp.feed_update(ctx.bot, update)
    assert any(isinstance(m, (EditMessageText, SendMessage)) for m in bot_session.requests[-3:])
    assert any(isinstance(m, AnswerCallbackQuery) for m in bot_session.requests)


async def test_non_admin_cannot_open_admin_panel(
    ctx: AppContext, bot_session: RecordingSession, dispatcher: Dispatcher
) -> None:
    dp = dispatcher
    user = TgUser(id=4242, is_bot=False, first_name="Eve", language_code="en")
    update = Update(
        update_id=3,
        message=Message(
            message_id=3,
            date=datetime.now(UTC),
            chat=Chat(id=4242, type="private"),
            from_user=user,
            text="/admin",
        ),
    )
    await dp.feed_update(ctx.bot, update)
    texts = " ".join(bot_session.sent_texts())
    assert "Admin panel" not in texts
    assert "didn't get that" in texts  # falls through to the generic fallback

    bot_session.requests.clear()
    admin = TgUser(id=ADMIN_ID, is_bot=False, first_name="Boss", language_code="en")
    update = Update(
        update_id=4,
        message=Message(
            message_id=4,
            date=datetime.now(UTC),
            chat=Chat(id=ADMIN_ID, type="private"),
            from_user=admin,
            text="/admin",
        ),
    )
    await dp.feed_update(ctx.bot, update)
    assert any("Admin panel" in t for t in bot_session.sent_texts())


async def test_domain_errors_are_translated(
    ctx: AppContext, bot_session: RecordingSession, dispatcher: Dispatcher
) -> None:
    from app.keyboards.callbacks import OrderCB

    await dispatcher.feed_update(ctx.bot, _start_update(779, None))  # registers an Uzbek-speaking user
    user = TgUser(id=779, is_bot=False, first_name="Zarina", language_code="uz")
    msg = Message(
        message_id=60, date=datetime.now(UTC), chat=Chat(id=779, type="private"), from_user=user, text="x"
    )
    bot_session.requests.clear()
    update = Update(
        update_id=9,
        callback_query=CallbackQuery(
            id="cb9",
            from_user=user,
            chat_instance="ci",
            message=msg,
            data=OrderCB(action="cancel", order_id="PRM-NOPE123").pack(),
        ),
    )
    await dispatcher.feed_update(ctx.bot, update)
    answers = [m for m in bot_session.requests if isinstance(m, AnswerCallbackQuery)]
    assert answers and answers[-1].text is not None and "Topilmadi" in answers[-1].text
