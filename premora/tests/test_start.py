"""/start opens the shop as a Mini App: banner photo + WebApp button; the in-bot shop is gone."""

from __future__ import annotations

import dataclasses
from datetime import UTC, datetime

import pytest
from aiogram import Dispatcher
from aiogram.methods import SendMessage, SendPhoto, SetChatMenuButton
from aiogram.types import (
    CallbackQuery,
    Chat,
    FSInputFile,
    InlineKeyboardMarkup,
    Message,
    ReplyKeyboardRemove,
    Update,
)
from aiogram.types import User as TgUser

from app.config import Settings
from app.i18n import Translator
from app.keyboards.callbacks import LangCB, NavCB
from app.keyboards.user import order_notice_kb
from app.services.container import AppContext, Services
from tests.conftest import RecordingSession

WEBAPP = "https://shop.example/app/"


@pytest.fixture
def ctx(ctx: AppContext, settings: Settings, request: pytest.FixtureRequest) -> AppContext:
    """The shared context with a Mini App URL (``indirect`` parametrisation may pass another one)."""
    url = getattr(request, "param", WEBAPP)
    return dataclasses.replace(ctx, settings=settings.model_copy(update={"webapp_url": url}))


def _user(user_id: int = 901) -> TgUser:
    return TgUser(id=user_id, is_bot=False, first_name="Zarina", username="zarina", language_code="uz")


def _start(update_id: int = 1, user_id: int = 901, text: str = "/start") -> Update:
    return Update(
        update_id=update_id,
        message=Message(
            message_id=update_id,
            date=datetime.now(UTC),
            chat=Chat(id=user_id, type="private"),
            from_user=_user(user_id),
            text=text,
        ),
    )


def _callback(data: str, update_id: int = 5, user_id: int = 901) -> Update:
    msg = Message(
        message_id=40, date=datetime.now(UTC), chat=Chat(id=user_id, type="private"), from_user=_user(user_id)
    )
    return Update(
        update_id=update_id,
        callback_query=CallbackQuery(
            id=f"cb{update_id}", from_user=_user(user_id), chat_instance="ci", message=msg, data=data
        ),
    )


def _markup(photo: SendPhoto) -> InlineKeyboardMarkup:
    assert isinstance(photo.reply_markup, InlineKeyboardMarkup)
    return photo.reply_markup


async def test_start_sends_banner_with_webapp_button(
    ctx: AppContext, dispatcher: Dispatcher, bot_session: RecordingSession
) -> None:
    await dispatcher.feed_update(ctx.bot, _start())
    last = bot_session.requests[-1]
    assert isinstance(last, SendPhoto)
    assert isinstance(last.photo, FSInputFile) and str(last.photo.path).endswith("assets/banner.jpg")
    assert last.caption and "Zarina" in last.caption
    rows = _markup(last).inline_keyboard
    assert rows[0][0].web_app is not None and rows[0][0].web_app.url == WEBAPP
    assert [b.callback_data for b in rows[1]] == [
        NavCB(action="support").pack(),
        NavCB(action="lang").pack(),
    ]
    # a brand-new user never had the old reply keyboard
    assert not any(isinstance(m, SendMessage) for m in bot_session.requests)


async def test_returning_user_loses_old_reply_keyboard(
    ctx: AppContext, dispatcher: Dispatcher, bot_session: RecordingSession
) -> None:
    await dispatcher.feed_update(ctx.bot, _start(1))
    bot_session.requests.clear()
    await dispatcher.feed_update(ctx.bot, _start(2))
    first, last = bot_session.requests[0], bot_session.requests[-1]
    assert isinstance(first, SendMessage) and isinstance(first.reply_markup, ReplyKeyboardRemove)
    assert isinstance(last, SendPhoto)
    assert last.caption == Translator("uz")("welcome.back", name="Zarina")


@pytest.mark.parametrize("ctx", [None], indirect=True)
async def test_start_without_webapp_url_has_no_web_app_button(
    ctx: AppContext, dispatcher: Dispatcher, bot_session: RecordingSession
) -> None:
    await dispatcher.feed_update(ctx.bot, _start())
    last = bot_session.requests[-1]
    assert isinstance(last, SendPhoto)
    buttons = [b for row in _markup(last).inline_keyboard for b in row]
    assert buttons and all(b.web_app is None for b in buttons)


async def test_start_uses_admin_banner_file_id(
    ctx: AppContext, dispatcher: Dispatcher, bot_session: RecordingSession
) -> None:
    async with ctx.session_factory() as session:
        await Services(session, ctx).config.set("welcome_banner", "AgACbanner42", actor_id=None)
    await dispatcher.feed_update(ctx.bot, _start())
    photos = bot_session.sent_photos()
    assert photos and photos[-1].photo == "AgACbanner42"


async def test_help_and_language_buttons(
    ctx: AppContext, dispatcher: Dispatcher, bot_session: RecordingSession
) -> None:
    await dispatcher.feed_update(ctx.bot, _start())
    bot_session.requests.clear()
    await dispatcher.feed_update(ctx.bot, _callback(NavCB(action="support").pack(), 6))
    texts = [getattr(m, "text", None) or getattr(m, "caption", None) or "" for m in bot_session.requests]
    assert any(Translator("uz")("support.title")[:20] in t for t in texts)

    bot_session.requests.clear()
    await dispatcher.feed_update(ctx.bot, _callback(LangCB(code="en").pack(), 7))
    photos = bot_session.sent_photos()
    assert photos, "after a language change the shop screen is sent again in the new language"
    rows = _markup(photos[-1]).inline_keyboard
    assert rows[0][0].text == Translator("en")("start.open_shop")


def test_old_shop_routers_are_gone(dispatcher: Dispatcher) -> None:
    names = {r.name for r in dispatcher.sub_routers}
    assert {"start", "support", "stars_legacy"} <= names
    assert not names & {"products", "payments", "orders"}


async def test_menu_button_points_at_mini_app(ctx: AppContext, bot_session: RecordingSession) -> None:
    from app.main import set_menu_button

    await set_menu_button(ctx.bot, ctx.settings)
    [call] = [m for m in bot_session.requests if isinstance(m, SetChatMenuButton)]
    assert call.menu_button is not None
    assert call.menu_button.web_app.url == WEBAPP  # type: ignore[union-attr]

    bot_session.requests.clear()
    await set_menu_button(ctx.bot, ctx.settings.model_copy(update={"webapp_url": None}))
    assert not bot_session.requests


def test_order_notice_opens_order_in_mini_app() -> None:
    t = Translator("en")
    rows = order_notice_kb(t, "PRM-ABC123", WEBAPP).inline_keyboard
    assert rows[0][0].web_app is not None
    assert rows[0][0].web_app.url == WEBAPP + "#/orders/PRM-ABC123"
    fallback = [b for row in order_notice_kb(t, "PRM-ABC123", None).inline_keyboard for b in row]
    assert all(b.web_app is None for b in fallback)


async def test_start_support_payload_opens_support(
    ctx: AppContext, dispatcher: Dispatcher, bot_session: RecordingSession
) -> None:
    """The Mini App's "Yordam" link (``?start=support``) lands on the support home, not a referral."""
    await dispatcher.feed_update(ctx.bot, _start(text="/start support"))
    last = bot_session.requests[-1]
    assert isinstance(last, SendMessage)
    assert Translator("uz")("support.title")[:20] in last.text
    assert not bot_session.sent_photos()
    async with ctx.session_factory() as session:
        user = await Services(session, ctx).users.get(901)
        assert user is not None and user.referral_payload is None
