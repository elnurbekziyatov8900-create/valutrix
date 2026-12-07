from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from app.handlers.common import show
from app.i18n import Translator
from app.keyboards.callbacks import NavCB
from app.keyboards.user import shop_kb
from app.services.container import Services

router = Router(name="navigation")


@router.callback_query(NavCB.filter(F.action == "home"))
async def cb_home(callback: CallbackQuery, state: FSMContext, services: Services, t: Translator) -> None:
    await state.clear()
    await show(callback, t("home"), shop_kb(t, services.ctx.settings.webapp_url))
