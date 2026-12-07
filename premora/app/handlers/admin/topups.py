"""Review of wallet top-ups paid by card transfer or Click QR: approve, approve another amount, or reject."""

from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.handlers.common import show
from app.keyboards.admin import btn, cancel_kb, cb, home_row, rows, topup_review_kb
from app.keyboards.callbacks import AdminCB
from app.services.container import Services
from app.states import AdminStates
from app.utils.text import esc, fmt_dt, money

router = Router(name="admin.topups")
_DIGITS = re.compile(r"[\s_.,']")


def parse_amount(text: str) -> int | None:
    cleaned = _DIGITS.sub("", text.strip().lower().removesuffix("so'm").removesuffix("som"))
    return int(cleaned) if cleaned.isdigit() and 0 < int(cleaned) <= 1_000_000_000 else None


async def _mark_caption(callback: CallbackQuery, note: str) -> None:
    message = callback.message
    if isinstance(message, Message) and message.photo:
        await message.edit_caption(caption=f"{message.caption or ''}\n\n{note}", reply_markup=None)


@router.callback_query(AdminCB.filter((F.section == "topups") & (F.action == "")))
async def cb_list(callback: CallbackQuery, state: FSMContext, services: Services) -> None:
    await state.clear()
    pending = await services.topups.list_for_review()
    lines = ["💳 <b>Top-ups waiting for review</b>", "━━━━━━━━━━━━━━━━━━"]
    if not pending:
        lines.append("Nothing to review 🎉")
    buttons = [
        [btn(f"{p.public_id} · {money(p.amount)} · {fmt_dt(p.created_at)}", "topups", "view", p.id)]
        for p in pending
    ]
    lines += [f"• <code>{p.public_id}</code> — {money(p.amount)} (user {p.user_id})" for p in pending]
    await show(callback, "\n".join(lines), rows(*buttons, home_row()))


@router.callback_query(AdminCB.filter((F.section == "topups") & (F.action == "view")))
async def cb_view(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    payment = await services.topups.get(callback_data.id)
    if payment is None or payment.receipt_file_id is None:
        await callback.answer("Not found", show_alert=True)
        return
    user = await services.users.get(payment.user_id)
    await callback.answer()
    if isinstance(callback.message, Message):
        await callback.message.answer_photo(
            payment.receipt_file_id,
            caption=(
                f"💳 <b>Top-up</b> <code>{payment.public_id}</code>\n"
                f"👤 {esc(user.display_name)} (<code>{user.user_id}</code>)\n"
                f"💰 <b>{money(payment.amount)}</b> · {payment.status.value}"
            ),
            reply_markup=topup_review_kb(payment.id),
        )


@router.callback_query(AdminCB.filter((F.section == "topups") & (F.action == "ok")))
async def cb_approve(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    payment = await services.topups.get(callback_data.id)
    if payment is None:
        await callback.answer("Not found", show_alert=True)
        return
    amount = payment.amount
    if not await services.topups.credit(payment.id, amount, actor_id=callback.from_user.id):
        await callback.answer("Already processed", show_alert=True)
        return
    await callback.answer("Credited ✅")
    await _mark_caption(callback, f"✅ Approved {money(amount)} by {esc(callback.from_user.full_name)}")


@router.callback_query(AdminCB.filter((F.section == "topups") & F.action.in_({"amt", "no"})))
async def cb_ask(
    callback: CallbackQuery, callback_data: AdminCB, state: FSMContext, services: Services
) -> None:
    payment = await services.topups.get(callback_data.id)
    if payment is None or payment.status.value != "PENDING":
        await callback.answer("Already processed", show_alert=True)
        return
    await state.update_data(topup_id=payment.id)
    await callback.answer()
    if callback_data.action == "amt":
        await state.set_state(AdminStates.topup_amount)
        prompt = f"✏️ Top-up <code>{payment.public_id}</code>: send the amount that actually arrived (so'm)."
    else:
        await state.set_state(AdminStates.topup_reason)
        prompt = f"❌ Top-up <code>{payment.public_id}</code>: send the reason (the customer will see it)."
    if isinstance(callback.message, Message):
        await callback.message.answer(prompt, reply_markup=cancel_kb(cb("topups")))


@router.message(AdminStates.topup_amount, F.text)
async def amount_input(message: Message, state: FSMContext, services: Services) -> None:
    amount = parse_amount(message.text or "")
    if amount is None:
        await message.answer(
            "⚠️ Send a whole number of so'm, e.g. 45000.", reply_markup=cancel_kb(cb("topups"))
        )
        return
    payment_id = int((await state.get_data())["topup_id"])
    await state.clear()
    assert message.from_user
    ok = await services.topups.credit(payment_id, amount, actor_id=message.from_user.id)
    await message.answer(f"✅ Credited {money(amount)}." if ok else "ℹ️ Already processed.")


@router.message(AdminStates.topup_reason, F.text)
async def reason_input(message: Message, state: FSMContext, services: Services) -> None:
    reason = (message.text or "").strip()
    if not 1 <= len(reason) <= 200:
        await message.answer("⚠️ 1–200 characters, please.", reply_markup=cancel_kb(cb("topups")))
        return
    payment_id = int((await state.get_data())["topup_id"])
    await state.clear()
    assert message.from_user
    ok = await services.topups.reject(payment_id, actor_id=message.from_user.id, reason=reason)
    await message.answer("❌ Rejected, the customer was told why." if ok else "ℹ️ Already processed.")
