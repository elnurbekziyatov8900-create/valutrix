from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.database.models import User
from app.handlers.common import show
from app.keyboards.admin import btn, cancel_kb, cb, home_row, rows
from app.keyboards.callbacks import AdminCB
from app.services.container import Services
from app.states import AdminStates
from app.utils.text import esc, fmt_dt, stars, truncate

router = Router(name="admin.users")


def profile_text(u: User, source: str) -> str:
    return (
        f"👤 <b>{esc(u.display_name)}</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f'🆔 <code>{u.user_id}</code> · <a href="tg://user?id={u.user_id}">open chat</a>\n'
        f"📛 {esc(u.first_name)} {esc(u.last_name or '')}\n"
        f"🌐 Language: {u.language_code}\n"
        f"🔗 Source: {esc(source)}\n"
        f"🗓 First seen: {fmt_dt(u.first_seen_at)}\n"
        f"🕒 Last seen: {fmt_dt(u.last_seen_at)}\n"
        f"📦 Orders: {u.total_orders} · 💰 Spent: {stars(u.total_spent)}\n"
        f"👛 Wallet: {stars(u.balance)}\n"
        f"⛔ Blocked: {'yes' if u.is_blocked else 'no'}"
    )


async def _profile(event: CallbackQuery | Message, services: Services, user_id: int) -> None:
    u = await services.users.get(user_id)
    source = "organic"
    if u.referral_source_id:
        src = await services.referrals.repo.get_source(u.referral_source_id)
        source = src.code if src else "?"
        if u.referral_campaign_id:
            camp = await services.referrals.repo.get_campaign_by_id(u.referral_campaign_id)
            source += f" / {camp.code}" if camp else ""
    elif u.referral_payload:
        source = f"unknown ({u.referral_payload})"
    markup = rows(
        [
            btn(
                "✅ Unblock" if u.is_blocked else "⛔ Block",
                "users",
                "unblock" if u.is_blocked else "block",
                u.user_id,
            )
        ],
        [btn("📦 Orders", "users", "orders", u.user_id)],
        home_row(cb("users")),
    )
    await show(event, profile_text(u, source), markup)


@router.callback_query(AdminCB.filter((F.section == "users") & (F.action == "")))
async def cb_users(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.user_search)
    await show(
        callback, "👥 <b>Users</b>\n\nSend a Telegram user ID, @username or name to search.", cancel_kb()
    )


@router.message(AdminStates.user_search, F.text)
async def user_search(message: Message, state: FSMContext, services: Services) -> None:
    found = await services.users.search((message.text or "")[:64])
    if not found:
        await message.answer("🔍 No users found. Try another query.", reply_markup=cancel_kb())
        return
    await state.clear()
    if len(found) == 1:
        await _profile(message, services, found[0].user_id)
        return
    buttons = [
        [btn(truncate(f"{u.display_name} · {u.user_id}", 60), "users", "view", u.user_id)] for u in found
    ]
    await message.answer(f"🔍 Found {len(found)} users:", reply_markup=rows(*buttons, home_row(cb("users"))))


@router.callback_query(AdminCB.filter((F.section == "users") & (F.action == "view")))
async def cb_view(
    callback: CallbackQuery, callback_data: AdminCB, state: FSMContext, services: Services
) -> None:
    await state.clear()
    await _profile(callback, services, callback_data.id)


@router.callback_query(AdminCB.filter((F.section == "users") & F.action.in_({"block", "unblock"})))
async def cb_block(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    if callback_data.id == callback.from_user.id:
        await callback.answer("You can't block yourself.", show_alert=True)
        return
    await services.users.set_blocked(
        callback_data.id, callback_data.action == "block", actor_id=callback.from_user.id
    )
    await _profile(callback, services, callback_data.id)


@router.callback_query(AdminCB.filter((F.section == "users") & (F.action == "orders")))
async def cb_user_orders(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    orders = await services.orders.orders.list_for_user(callback_data.id, None, limit=15)
    buttons = [
        [
            btn(
                truncate(
                    f"{o.public_id} · {o.status.value} · {o.item.variant_name} · {stars(o.total_amount)}", 60
                ),
                "orders",
                "view",
                o.id,
            )
        ]
        for o in orders
    ]
    text = f"📦 <b>Orders of</b> <code>{callback_data.id}</code>" + ("" if orders else "\n\nNo orders yet.")
    await show(callback, text, rows(*buttons, home_row(cb("users", "view", callback_data.id))))
