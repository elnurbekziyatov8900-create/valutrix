from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.handlers.common import show
from app.keyboards.admin import btn, cancel_kb, cb, confirm_kb, home_row, rows
from app.keyboards.callbacks import AdminCB
from app.services.container import Services
from app.states import AdminStates
from app.utils.text import esc, stars

router = Router(name="admin.referrals")


@router.callback_query(AdminCB.filter((F.section == "refs") & (F.action == "")))
async def cb_refs(callback: CallbackQuery, state: FSMContext, services: Services) -> None:
    await state.clear()
    stats = await services.referrals.stats()
    lines = ["🔗 <b>Referral sources</b>", "<i>users · buyers · purchases · revenue · conversion</i>", ""]
    for s in stats:
        lines.append(
            f"<b>{esc(s.code)}</b>: {s.users} · {s.buyers} · {s.purchases} · {stars(s.revenue)} · "
            f"{s.conversion_rate:.1f}%" + (f" · ↩️ {s.revisits} revisits" if s.revisits else "")
        )
    sources = await services.referrals.list_sources()
    buttons = [
        [btn(f"{'🟢' if src.is_active else '🔴'} {src.code} — {src.name}", "refs", "view", src.id)]
        for src in sources
    ]
    buttons.append([btn("➕ New source", "refs", "new")])
    await show(callback, "\n".join(lines), rows(*buttons, home_row()))


async def _show_source(event: CallbackQuery | Message, services: Services, source_id: int) -> None:
    src = await services.referrals.get_source(source_id)
    link = services.referrals.deep_link(src.code)
    lines = [
        f"🔗 <b>{esc(src.name)}</b> ({esc(src.code)}) {'🟢' if src.is_active else '🔴'}",
        "━━━━━━━━━━━━━━━━━━",
        f"🤖 Bot: {'@' + esc(src.bot_username) if src.bot_username else '—'}",
        f"🔑 API key: {esc(src.api_key_prefix) + '…' if src.api_key_prefix else 'not generated'}",
        f"🌐 Deep link:\n<code>{link}</code>",
    ]
    if src.campaigns:
        lines.append("\n<b>Campaigns</b>:")
        for c in src.campaigns:
            lines.append(f"• {esc(c.code)}: <code>{services.referrals.deep_link(src.code, c.code)}</code>")
    markup = rows(
        [
            btn("🔑 Generate API key", "refs", "apikey", src.id),
            btn("➕ Campaign", "refs", "campaign", src.id),
        ],
        [
            btn("📋 Integration snippet", "refs", "snippet", src.id),
            btn("🔴 Disable" if src.is_active else "🟢 Enable", "refs", "toggle", src.id),
        ],
        home_row(cb("refs")),
    )
    await show(event, "\n".join(lines), markup)


@router.callback_query(AdminCB.filter((F.section == "refs") & (F.action == "view")))
async def cb_view(
    callback: CallbackQuery, callback_data: AdminCB, state: FSMContext, services: Services
) -> None:
    await state.clear()
    await _show_source(callback, services, callback_data.id)


@router.callback_query(AdminCB.filter((F.section == "refs") & (F.action == "toggle")))
async def cb_toggle(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    await services.referrals.toggle_source(callback_data.id, actor_id=callback.from_user.id)
    await _show_source(callback, services, callback_data.id)


@router.callback_query(AdminCB.filter((F.section == "refs") & (F.action == "new")))
async def cb_new(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.source_code)
    await show(
        callback,
        "🔗 <b>New source</b>\n\nSend a short code (lowercase letters, digits, '-'), e.g. "
        "<code>birthday</code>. The deep link will be <code>?start=source_CODE</code>.",
        cancel_kb(cb("refs")),
    )


@router.message(AdminStates.source_code, F.text)
async def source_code(message: Message, state: FSMContext) -> None:
    await state.update_data(code=(message.text or "").strip().lower()[:24])
    await state.set_state(AdminStates.source_name)
    await message.answer(
        "Send a display name (e.g. <i>Birthday Bot</i>):", reply_markup=cancel_kb(cb("refs"))
    )


@router.message(AdminStates.source_name, F.text)
async def source_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=(message.text or "")[:64])
    await state.set_state(AdminStates.source_bot)
    await message.answer(
        "Send the partner bot @username (or <code>-</code> to skip):", reply_markup=cancel_kb(cb("refs"))
    )


@router.message(AdminStates.source_bot, F.text)
async def source_bot(message: Message, state: FSMContext, services: Services) -> None:
    data = await state.get_data()
    assert message.from_user
    source = await services.referrals.create_source(
        str(data["code"]),
        str(data["name"]),
        None if message.text == "-" else message.text,
        actor_id=message.from_user.id,
    )
    await state.clear()
    await _show_source(message, services, source.id)


@router.callback_query(AdminCB.filter((F.section == "refs") & (F.action == "campaign")))
async def cb_campaign(callback: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    await state.set_state(AdminStates.campaign_code)
    await state.update_data(source_id=callback_data.id)
    await show(
        callback,
        "Send the campaign code (e.g. <code>newyear</code>):",
        cancel_kb(cb("refs", "view", callback_data.id)),
    )


@router.message(AdminStates.campaign_code, F.text)
async def campaign_code(message: Message, state: FSMContext, services: Services) -> None:
    source_id = int((await state.get_data())["source_id"])
    assert message.from_user
    code = (message.text or "").strip().lower()
    await services.referrals.create_campaign(source_id, code, code, actor_id=message.from_user.id)
    await state.clear()
    await _show_source(message, services, source_id)


@router.callback_query(AdminCB.filter((F.section == "refs") & (F.action == "apikey")))
async def cb_apikey(callback: CallbackQuery, callback_data: AdminCB) -> None:
    await show(
        callback,
        "🔑 Generate a new partner API key? The previous key (if any) stops working immediately.",
        confirm_kb(cb("refs", "apikey_yes", callback_data.id), cb("refs", "view", callback_data.id)),
    )


@router.callback_query(AdminCB.filter((F.section == "refs") & (F.action == "apikey_yes")))
async def cb_apikey_yes(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    key = await services.referrals.rotate_api_key(callback_data.id, actor_id=callback.from_user.id)
    await show(
        callback,
        "🔑 <b>New API key</b> — copy it now, it will not be shown again:\n\n"
        f"<tg-spoiler><code>{key}</code></tg-spoiler>\n\n"
        "Put it into the partner bot's environment as <code>PREMORA_API_KEY</code>.",
        rows(home_row(cb("refs", "view", callback_data.id))),
    )


@router.callback_query(AdminCB.filter((F.section == "refs") & (F.action == "snippet")))
async def cb_snippet(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    src = await services.referrals.get_source(callback_data.id)
    settings = services.ctx.settings
    text = (
        f"📋 <b>Integration for {esc(src.name)}</b>\n\n"
        "1) Copy <code>integrations/premora_promo.py</code> into the partner bot.\n"
        "2) Set environment variables there:\n"
        f"<code>PREMORA_BOT_USERNAME={esc(settings.bot_username)}\n"
        f"PREMORA_SOURCE={esc(src.code)}\n"
        "PREMORA_API_URL=https://&lt;your-premora-host&gt;\n"
        "PREMORA_API_KEY=&lt;key from 🔑 Generate API key&gt;</code>\n"
        "3) Show the promo in the bot's own welcome/menu:\n"
        "<code>await promo.send(bot, chat_id, lang=user_lang)</code>\n\n"
        f"Plain link (works without the API):\n<code>{services.referrals.deep_link(src.code)}</code>"
    )
    await show(callback, text, rows(home_row(cb("refs", "view", src.id))))
