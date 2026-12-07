from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.handlers.common import show
from app.keyboards.admin import dashboard_kb
from app.keyboards.callbacks import AdminCB
from app.services.container import Services
from app.utils.text import money

router = Router(name="admin.dashboard")


async def _dashboard_text(services: Services) -> str:
    s = await services.stats.dashboard()
    return (
        "👑 <b>PREMORA · Admin panel</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"👥 Users: <b>{s.total_users}</b> (+{s.new_today} today)\n"
        f"💰 Revenue: <b>{money(s.revenue)}</b> · {s.paid_orders} paid orders\n"
        f"🛎 Need fulfillment: <b>{s.needs_fulfillment}</b>\n"
        f"⏳ Awaiting payment: <b>{s.pending_payment}</b>\n\n"
        "Choose a section:"
    )


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext, services: Services) -> None:
    await state.clear()
    await message.answer(await _dashboard_text(services), reply_markup=dashboard_kb())


@router.callback_query(AdminCB.filter(F.section == "home"))
async def cb_home(callback: CallbackQuery, state: FSMContext, services: Services) -> None:
    await state.clear()
    await show(callback, await _dashboard_text(services), dashboard_kb())
