from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.handlers.common import show
from app.keyboards.admin import btn, cancel_kb, cb, home_row, rows
from app.keyboards.callbacks import AdminCB
from app.services.container import Services
from app.states import AdminStates
from app.utils.text import esc, money, normalize_username

router = Router(name="admin.settings")

LABELS = {
    "maintenance_mode": "🛠 Maintenance mode",
    "sales_enabled": "🛒 Sales enabled",
    "auto_fulfillment": "⚡ Automatic delivery (Premium / Gifts)",
}


async def _render(event: CallbackQuery | Message, services: Services, bot: Bot) -> None:
    values = await services.config.all()
    try:
        balance = money(int((await bot.get_my_star_balance()).amount))
    except TelegramAPIError:
        balance = "unavailable"
    lines = ["⚙️ <b>Settings</b>", "━━━━━━━━━━━━━━━━━━"]
    for key, label in LABELS.items():
        lines.append(f"{label}: <b>{'ON' if values.get(key) else 'OFF'}</b>")
    support = values.get("support_username")
    lines.append(f"🎧 Support contact: {('@' + esc(support)) if support else '—'}")
    lines.append(f"⭐ Bot Stars balance: <b>{balance}</b>")
    lines.append(
        "\n<i>Automatic delivery spends the bot's own Stars balance (giftPremiumSubscription / sendGift). "
        "Keep it funded, or leave it OFF to fulfil every order manually.</i>"
    )
    buttons = [
        [btn(f"{'🟢' if values.get(k) else '🔴'} {v}", "settings", "toggle", extra=k)]
        for k, v in LABELS.items()
    ]
    buttons.append([btn("🎧 Set support contact", "settings", "support")])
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
