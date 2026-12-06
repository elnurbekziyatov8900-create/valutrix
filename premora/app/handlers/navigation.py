from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.filters import MenuButton
from app.handlers.common import show
from app.i18n import Translator
from app.keyboards.callbacks import NavCB
from app.keyboards.user import about_kb

router = Router(name="navigation")
router.message.filter(F.chat.type == "private")


@router.message(MenuButton("menu.about"))
async def menu_about(message: Message, state: FSMContext, t: Translator) -> None:
    await state.clear()
    await message.answer(t("about.text"), reply_markup=about_kb(t), disable_web_page_preview=True)


@router.callback_query(NavCB.filter(F.action == "home"))
async def cb_home(callback: CallbackQuery, state: FSMContext, t: Translator) -> None:
    await state.clear()
    await show(callback, t("home"))
