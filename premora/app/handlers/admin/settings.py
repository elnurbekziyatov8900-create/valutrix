from __future__ import annotations

import re

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.handlers.common import show
from app.keyboards.admin import btn, cancel_kb, cb, home_row, rows
from app.keyboards.callbacks import AdminCB
from app.services.bot_stars_service import FUND_PRESETS, BotStarsService, fund_kb
from app.services.container import Services
from app.services.product_service import PREMIUM_GIFT_STAR_COST
from app.states import AdminStates
from app.utils.text import esc, mask_card, money, normalize_username, stars

router = Router(name="admin.settings")

LABELS = {
    "maintenance_mode": "🛠 Maintenance mode",
    "sales_enabled": "🛒 Sales enabled",
    "auto_fulfillment": "⚡ Automatic delivery (Premium / Gifts)",
}


async def _render(event: CallbackQuery | Message, services: Services, bot: Bot) -> None:
    values = await services.config.all()
    try:
        balance = stars(int((await bot.get_my_star_balance()).amount))
    except TelegramAPIError:
        balance = "unavailable"
    lines = ["⚙️ <b>Settings</b>", "━━━━━━━━━━━━━━━━━━"]
    for key, label in LABELS.items():
        lines.append(f"{label}: <b>{'ON' if values.get(key) else 'OFF'}</b>")
    support = values.get("support_username")
    lines.append(f"🎧 Support contact: {('@' + esc(support)) if support else '—'}")
    lines.append(f"⭐ Bot Stars balance: <b>{balance}</b>")
    lines.append(f"💳 Top-up cards: <b>{len(values.get('topup_cards') or [])}</b>")
    lines.append(f"↕️ Top-up limits: {money(int(values['topup_min']))} – {money(int(values['topup_max']))}")
    lines.append(f"🖼 Welcome banner: {'custom' if values.get('welcome_banner') else 'default'}")
    lines.append(
        "\n<i>Automatic delivery spends the bot's own Stars balance (giftPremiumSubscription / sendGift). "
        "Keep it funded, or leave it OFF to fulfil every order manually.</i>"
    )
    buttons = [
        [btn(f"{'🟢' if values.get(k) else '🔴'} {v}", "settings", "toggle", extra=k)]
        for k, v in LABELS.items()
    ]
    buttons.append([btn("⭐ Bot Stars balance", "settings", "stars")])
    buttons.append([btn("🎧 Set support contact", "settings", "support")])
    buttons.append([btn("💳 Top-up cards", "settings", "cards"), btn("↕️ Limits", "settings", "limits")])
    buttons.append([btn("🖼 Welcome banner", "settings", "banner")])
    await show(event, "\n".join(lines), rows(*buttons, home_row()))


@router.callback_query(AdminCB.filter((F.section == "settings") & (F.action == "")))
async def cb_settings(callback: CallbackQuery, state: FSMContext, services: Services, bot: Bot) -> None:
    await state.clear()
    await _render(callback, services, bot)


@router.callback_query(AdminCB.filter((F.section == "settings") & (F.action == "toggle")))
async def cb_toggle(callback: CallbackQuery, callback_data: AdminCB, services: Services, bot: Bot) -> None:
    if callback_data.extra not in LABELS:
        await callback.answer("Unknown setting", show_alert=True)
        return
    await services.config.toggle(callback_data.extra, actor_id=callback.from_user.id)
    await _render(callback, services, bot)


@router.callback_query(AdminCB.filter((F.section == "settings") & (F.action == "stars")))
async def cb_stars(callback: CallbackQuery, services: Services) -> None:
    balance = await BotStarsService(services.session, services.ctx).balance()
    lines = ["⭐ <b>Bot Stars balance</b>", "━━━━━━━━━━━━━━━━━━"]
    if balance is None:
        lines.append("Balance: <b>unavailable</b> (Telegram did not answer)")
    else:
        lines.append(f"Balance: <b>{stars(balance)}</b>")
        lines.append("Enough for Premium gifts:")
        for months, cost in PREMIUM_GIFT_STAR_COST.items():
            lines.append(f"• {months} months ({stars(cost)}): <b>{balance // cost}</b>")
    auto = await services.config.get("auto_fulfillment")
    lines.append(f"\n⚡ Automatic delivery: <b>{'ON' if auto else 'OFF'}</b>")
    lines.append(
        "\n<i>Pick an amount: the bot sends you a Stars invoice, and what you pay goes to the bot's own "
        "balance. Orders waiting for Stars are delivered right after the payment.</i>"
    )
    await show(callback, "\n".join(lines), fund_kb())


@router.callback_query(AdminCB.filter((F.section == "settings") & (F.action == "stars_pay")))
async def cb_stars_pay(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    if callback_data.id not in FUND_PRESETS:
        await callback.answer("Unknown amount", show_alert=True)
        return
    await BotStarsService(services.session, services.ctx).send_fund_invoice(
        callback.from_user.id, callback_data.id
    )
    await callback.answer("Invoice sent — pay it below.")


@router.callback_query(AdminCB.filter((F.section == "settings") & (F.action == "support")))
async def cb_support(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.support_username)
    await show(
        callback,
        "🎧 Send the public support @username (or <code>-</code> to hide it):",
        cancel_kb(cb("settings")),
    )


@router.message(AdminStates.support_username, F.text)
async def support_input(message: Message, state: FSMContext, services: Services, bot: Bot) -> None:
    value = None if message.text == "-" else normalize_username(message.text or "")
    if message.text != "-" and value is None:
        await message.answer("⚠️ Invalid username, try again.", reply_markup=cancel_kb(cb("settings")))
        return
    assert message.from_user
    await services.config.set("support_username", value, actor_id=message.from_user.id)
    await state.clear()
    await _render(message, services, bot)


# --- top-up cards -------------------------------------------------------------------------------
async def _render_cards(event: CallbackQuery | Message, services: Services) -> None:
    cards = list(await services.config.get("topup_cards") or [])
    lines = [
        "💳 <b>Top-up cards</b>",
        "Customers transfer money to one of these cards.",
        "━━━━━━━━━━━━━━━━━━",
    ]
    lines += [
        f"{i + 1}. {esc(c['label'])} · <code>{c['number']}</code> · {esc(c['holder'])}"
        for i, c in enumerate(cards)
    ]
    if not cards:
        lines.append("No cards yet — card top-ups are switched off.")
    buttons = [
        [btn(f"🗑 {c['label']} {mask_card(c['number'])}", "settings", "carddel", extra=str(i))]
        for i, c in enumerate(cards)
    ]
    buttons.append([btn("➕ Add card", "settings", "cardadd")])
    await show(event, "\n".join(lines), rows(*buttons, home_row(cb("settings"))))


@router.callback_query(AdminCB.filter((F.section == "settings") & (F.action == "cards")))
async def cb_cards(callback: CallbackQuery, state: FSMContext, services: Services) -> None:
    await state.clear()
    await _render_cards(callback, services)


@router.callback_query(AdminCB.filter((F.section == "settings") & (F.action == "cardadd")))
async def cb_card_add(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.card_add)
    await show(
        callback,
        "➕ Send the card in one line:\n<code>Label | card number | holder name</code>\n\n"
        "Example: <code>Humo | 9860 1234 5678 9012 | ALI VALIYEV</code>",
        cancel_kb(cb("settings", "cards")),
    )


def parse_card(text: str) -> dict[str, str] | None:
    parts = [p.strip() for p in text.split("|")]
    if len(parts) != 3:
        return None
    label, number, holder = parts
    digits = re.sub(r"[\s-]", "", number)
    if not (1 <= len(label) <= 24 and digits.isdigit() and len(digits) == 16 and 2 <= len(holder) <= 64):
        return None
    return {"label": label, "number": digits, "holder": holder}


@router.message(AdminStates.card_add, F.text)
async def card_input(message: Message, state: FSMContext, services: Services) -> None:
    card = parse_card(message.text or "")
    if card is None:
        await message.answer(
            "⚠️ Format: <code>Label | 16-digit card number | holder</code>",
            reply_markup=cancel_kb(cb("settings", "cards")),
        )
        return
    assert message.from_user
    cards = list(await services.config.get("topup_cards") or [])
    if len(cards) >= 5:
        await message.answer("⚠️ At most 5 cards.")
        return
    cards.append(card)
    await services.config.set("topup_cards", cards, actor_id=message.from_user.id)
    await state.clear()
    await _render_cards(message, services)


@router.callback_query(AdminCB.filter((F.section == "settings") & (F.action == "carddel")))
async def cb_card_delete(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    cards = list(await services.config.get("topup_cards") or [])
    index = int(callback_data.extra) if callback_data.extra.isdigit() else -1
    if 0 <= index < len(cards):
        cards.pop(index)
        await services.config.set("topup_cards", cards, actor_id=callback.from_user.id)
    await _render_cards(callback, services)


# --- limits & banner --------------------------------------------------------------------------------
@router.callback_query(AdminCB.filter((F.section == "settings") & (F.action == "limits")))
async def cb_limits(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.topup_limits)
    await show(
        callback,
        "↕️ Send the minimum and maximum top-up in so'm, e.g. <code>5000 10000000</code>",
        cancel_kb(cb("settings")),
    )


def parse_limits(text: str) -> tuple[int, int] | None:
    numbers = [int(n) for n in re.findall(r"\d+", re.sub(r"(?<=\d)[ _.,'](?=\d{3}\b)", "", text))]
    if len(numbers) != 2:
        return None
    low, high = numbers
    return (low, high) if 1_000 <= low < high <= 100_000_000 else None


@router.message(AdminStates.topup_limits, F.text)
async def limits_input(message: Message, state: FSMContext, services: Services, bot: Bot) -> None:
    limits = parse_limits(message.text or "")
    if limits is None:
        await message.answer("⚠️ Two numbers, minimum first: <code>5000 10000000</code>")
        return
    assert message.from_user
    await services.config.set("topup_min", limits[0], actor_id=message.from_user.id)
    await services.config.set("topup_max", limits[1], actor_id=message.from_user.id)
    await state.clear()
    await _render(message, services, bot)


@router.callback_query(AdminCB.filter((F.section == "settings") & (F.action == "banner")))
async def cb_banner(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.banner_photo)
    await show(
        callback,
        "🖼 Send the photo shown on /start (or <code>-</code> to use the built-in banner).",
        cancel_kb(cb("settings")),
    )


@router.message(AdminStates.banner_photo, F.photo | (F.text == "-"))
async def banner_input(message: Message, state: FSMContext, services: Services, bot: Bot) -> None:
    assert message.from_user
    file_id = message.photo[-1].file_id if message.photo else None
    await services.config.set("welcome_banner", file_id, actor_id=message.from_user.id)
    await state.clear()
    await _render(message, services, bot)
