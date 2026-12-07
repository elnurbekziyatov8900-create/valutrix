"""/admin → Settings → Payment methods: which top-up methods work, what each is missing, and the exact
webhook URLs to give Click and Payme. Secret values are never shown, only whether they are set."""

from __future__ import annotations

from aiogram import Dispatcher
from aiogram.methods import EditMessageText
from pydantic import SecretStr

from app.config import Settings
from app.handlers.admin.payments import payment_methods_text, public_base_url
from app.keyboards.callbacks import AdminCB
from app.services.container import AppContext
from tests.conftest import ADMIN_ID, RecordingSession, register
from tests.test_admin_topups import _callback

SECRET = "s3cr3t-click-key"
CARDS = [{"label": "Humo", "number": "9860123412341234", "holder": "ALI VALIYEV"}]
VALUES = {"topup_cards": [], "topup_click_qr": None}


def _settings(settings: Settings, **update: object) -> Settings:
    return settings.model_copy(update={"webapp_url": "https://premora.up.railway.app/app/", **update})


def test_public_base_url(settings: Settings) -> None:
    assert public_base_url(settings) is None
    assert public_base_url(_settings(settings)) == "https://premora.up.railway.app"
    hook = _settings(settings, webhook_base_url="https://bot.example.uz/")
    assert public_base_url(hook) == "https://bot.example.uz"


def test_nothing_configured_lists_what_is_missing_and_the_urls(settings: Settings) -> None:
    text = payment_methods_text(_settings(settings), VALUES)
    assert "CLICK_SERVICE_ID" in text
    assert "CLICK_MERCHANT_ID" in text
    assert "CLICK_SECRET_KEY" in text
    assert "PAYME_MERCHANT_ID" in text
    assert "https://premora.up.railway.app/payments/click/prepare" in text
    assert "https://premora.up.railway.app/payments/click/complete" in text
    assert "https://premora.up.railway.app/payments/payme" in text


def test_configured_click_is_on_and_secret_is_never_shown(settings: Settings) -> None:
    keyed = _settings(
        settings,
        click_service_id=111,
        click_merchant_id=222,
        click_secret_key=SecretStr(SECRET),
        click_merchant_user_id=333,
    )
    values = {"topup_cards": CARDS, "topup_click_qr": "https://indoor.click.uz/pay?id=0000042&t=0"}
    text = payment_methods_text(keyed, values)
    assert SECRET not in text
    assert "CLICK_SERVICE_ID" not in text
    assert "111" in text  # the service id is not a secret and helps checking the cabinet
    assert text.count("✅") == 3  # Click, Click QR, card transfer; Payme is still off


def test_without_a_public_address_it_says_what_to_set(settings: Settings) -> None:
    text = payment_methods_text(settings, VALUES)
    assert "WEBAPP_URL" in text
    assert "/payments/click/prepare" in text


async def test_admin_opens_the_screen(
    ctx: AppContext,
    dispatcher: Dispatcher,
    bot_session: RecordingSession,
    services,  # type: ignore[no-untyped-def]
) -> None:
    await register(services, ADMIN_ID)
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="settings", action="payments"), photo=False)
    )
    edits = [m for m in bot_session.requests if isinstance(m, EditMessageText)]
    assert edits and "Payment methods" in edits[-1].text
