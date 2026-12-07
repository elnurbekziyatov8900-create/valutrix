from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.database.models import DiscountCode, DiscountType
from app.handlers.common import show
from app.keyboards.admin import btn, cancel_kb, cb, home_row, rows
from app.keyboards.callbacks import AdminCB
from app.services.container import Services
from app.services.errors import ValidationError
from app.states import AdminStates
from app.utils.text import esc, fmt_dt, money

router = Router(name="admin.discounts")


def _label(d: DiscountCode) -> str:
    value = f"{d.value}%" if d.discount_type is DiscountType.PERCENT else money(d.value)
    uses = f"{d.used_count}/{d.max_uses}" if d.max_uses else f"{d.used_count}/∞"
    return f"{'🟢' if d.is_active else '🔴'} {d.code} · −{value} · {uses}"


@router.callback_query(AdminCB.filter((F.section == "disc") & (F.action == "")))
async def cb_list(callback: CallbackQuery, state: FSMContext, services: Services) -> None:
    await state.clear()
    codes = await services.discounts.list()
    buttons = [[btn(_label(d), "disc", "view", d.id)] for d in codes]
    buttons.append([btn("➕ New promo code", "disc", "new")])
    await show(callback, "🎟 <b>Discounts</b>", rows(*buttons, home_row()))


@router.callback_query(AdminCB.filter((F.section == "disc") & (F.action == "view")))
async def cb_view(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    d = await services.discounts.get(callback_data.id)
    text = (
        f"🎟 <b>{esc(d.code)}</b>\n{_label(d)}\n"
        f"Per-user limit: {d.per_user_limit} · Min order: {money(d.min_order_amount)}\n"
        f"Valid until: {fmt_dt(d.valid_until)}"
    )
    await show(
        callback,
        text,
        rows(
            [btn("🔴 Disable" if d.is_active else "🟢 Enable", "disc", "toggle", d.id)], home_row(cb("disc"))
        ),
    )


@router.callback_query(AdminCB.filter((F.section == "disc") & (F.action == "toggle")))
async def cb_toggle(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    await services.discounts.toggle(callback_data.id, actor_id=callback.from_user.id)
    await cb_view(callback, callback_data, services)


@router.callback_query(AdminCB.filter((F.section == "disc") & (F.action == "new")))
async def cb_new(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.discount_code)
    await show(
        callback,
        "🎟 Send the promo code (3–32 letters/digits, e.g. <code>NEWYEAR10</code>):",
        cancel_kb(cb("disc")),
    )


@router.message(AdminStates.discount_code, F.text)
async def code_input(message: Message, state: FSMContext) -> None:
    await state.update_data(code=(message.text or "").strip().upper()[:32])
    await message.answer(
        "Choose the discount type:",
        reply_markup=rows(
            [
                btn("% Percent", "disc", "type", extra=DiscountType.PERCENT.value),
                btn("⭐ Fixed Stars", "disc", "type", extra=DiscountType.FIXED.value),
            ],
            home_row(cb("disc")),
        ),
    )


@router.callback_query(AdminCB.filter((F.section == "disc") & (F.action == "type")))
async def type_input(callback: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    await state.update_data(discount_type=callback_data.extra)
    await state.set_state(AdminStates.discount_value)
    hint = "percent (1–90)" if callback_data.extra == DiscountType.PERCENT.value else "amount of Stars"
    await show(callback, f"Send the discount value — {hint}:", cancel_kb(cb("disc")))


def _int(text: str | None) -> int:
    value = (text or "").strip()
    if not value.isdigit() or int(value) <= 0:
        raise ValidationError("number", i18n_key="admin.error.bad_number")
    return int(value)


@router.message(AdminStates.discount_value, F.text)
async def value_input(message: Message, state: FSMContext) -> None:
    await state.update_data(value=_int(message.text))
    await state.set_state(AdminStates.discount_max_uses)
    await message.answer(
        "Max total uses (or <code>-</code> for unlimited):", reply_markup=cancel_kb(cb("disc"))
    )


@router.message(AdminStates.discount_max_uses, F.text)
async def max_uses_input(message: Message, state: FSMContext, services: Services) -> None:
    data = await state.get_data()
    assert message.from_user
    discount = await services.discounts.create(
        code=str(data["code"]),
        discount_type=DiscountType(data["discount_type"]),
        value=int(data["value"]),
        max_uses=None if message.text == "-" else _int(message.text),
        actor_id=message.from_user.id,
    )
    await state.clear()
    await message.answer(f"✅ Created {_label(discount)}", reply_markup=rows(home_row(cb("disc"))))
