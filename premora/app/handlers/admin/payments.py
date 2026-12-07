"""/admin → Settings → 💳 Payment methods.

One screen that says which wallet top-up methods work right now, what each one is missing, and the
exact webhook URLs to give Click and Payme when connecting their merchant APIs. Only the *names* of
missing variables are shown: secret values never appear in a message.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from app.config import Settings
from app.handlers.common import show
from app.keyboards.admin import btn, home_row, rows
from app.keyboards.callbacks import AdminCB
from app.payments.card_transfer import configured_cards
from app.payments.click_qr import click_qr_url
from app.services.container import Services
from app.utils.text import esc

router = Router(name="admin.payments")

CLICK_PREPARE = "/payments/click/prepare"
CLICK_COMPLETE = "/payments/click/complete"
PAYME_ENDPOINT = "/payments/payme"


def public_base_url(settings: Settings) -> str | None:
    """The bot's public https origin: WEBHOOK_BASE_URL, else the origin of WEBAPP_URL."""
    if settings.webhook_base_url:
        return settings.webhook_base_url.rstrip("/")
    if settings.webapp_url:
        parts = urlsplit(settings.webapp_url)
        if parts.scheme and parts.netloc:
            return f"{parts.scheme}://{parts.netloc}"
    return None


def _state(on: bool) -> str:
    return "✅ ON" if on else "⛔️ OFF"


def _url(base: str | None, path: str) -> str:
    return f"<code>{esc((base or 'https://<your-domain>') + path)}</code>"


def payment_methods_text(settings: Settings, values: dict[str, Any]) -> str:
    base = public_base_url(settings)
    cards = configured_cards(values)
    qr = click_qr_url(values.get("topup_click_qr"))
    lines = ["💳 <b>Payment methods</b>", "━━━━━━━━━━━━━━━━━━", "<b>Confirmed by an admin</b>"]
    lines.append(f"🔳 Click QR — {_state(qr is not None)}")
    lines.append(f"💳 Card transfer — {_state(bool(cards))}" + (f" ({len(cards)} card(s))" if cards else ""))

    lines += ["", "<b>Automatic, credited in seconds</b>"]
    click_missing = [
        name
        for name, value in (
            ("CLICK_SERVICE_ID", settings.click_service_id),
            ("CLICK_MERCHANT_ID", settings.click_merchant_id),
            ("CLICK_SECRET_KEY", settings.click_secret_key),
        )
        if not value
    ]
    lines.append(f"⚡ Click (SHOP API) — {_state(not click_missing)}")
    if click_missing:
        lines.append(f"   Missing: {', '.join(click_missing)}")
    else:
        lines.append(f"   Service ID: <code>{settings.click_service_id}</code>")
    if not settings.click_merchant_user_id:
        lines.append("   Optional: CLICK_MERCHANT_USER_ID")
    lines.append(f"   Prepare URL: {_url(base, CLICK_PREPARE)}")
    lines.append(f"   Complete URL: {_url(base, CLICK_COMPLETE)}")

    payme_missing = [
        name
        for name, value in (
            ("PAYME_MERCHANT_ID", settings.payme_merchant_id),
            ("PAYME_KEY", settings.payme_key),
        )
        if not value
    ]
    payme_on = not payme_missing
    lines.append(
        f"⚡ Payme (Merchant API) — {_state(payme_on)}" + (" · test mode" if settings.payme_test_mode else "")
    )
    if payme_missing:
        lines.append(f"   Missing: {', '.join(payme_missing)}")
    lines.append(f"   Endpoint URL: {_url(base, PAYME_ENDPOINT)}")

    lines.append("")
    if base is None:
        lines.append(
            "⚠️ Set <code>WEBAPP_URL</code> (or <code>WEBHOOK_BASE_URL</code>) to see your real URLs."
        )
    lines.append(
        "<i>Give the URLs to Click / Payme when they connect your merchant account. Put the keys they give "
        "you into the server variables (Railway → Variables), never into chat, then restart. The webhook "
        "addresses answer only once their keys are set.</i>"
    )
    return "\n".join(lines)


@router.callback_query(AdminCB.filter((F.section == "settings") & (F.action == "payments")))
async def cb_payment_methods(callback: CallbackQuery, state: FSMContext, services: Services) -> None:
    await state.clear()
    text = payment_methods_text(services.ctx.settings, await services.config.all())
    buttons = [
        [btn("🔳 Click QR", "settings", "clickqr"), btn("💳 Top-up cards", "settings", "cards")],
        [btn("⬅️ Settings", "settings")],
    ]
    await show(callback, text, rows(*buttons, home_row()))
