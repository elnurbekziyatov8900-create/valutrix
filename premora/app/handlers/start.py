from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.database.models import User
from app.handlers.common import show
from app.i18n import Translator
from app.keyboards.callbacks import LangCB, NavCB
from app.keyboards.user import language_kb, main_menu
from app.services.container import Services
from app.utils.text import esc

router = Router(name="start")
router.message.filter(F.chat.type == "private")


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    command: CommandObject,
    state: FSMContext,
    services: Services,
    user: User,
    t: Translator,
    is_new_user: bool,
) -> None:
    await state.clear()
    if command.args:
        await services.referrals.attribute(user, is_new=is_new_user, payload=command.args)
        await services.session.commit()
    name = esc(user.first_name or user.display_name)
    key = "welcome.new" if is_new_user else "welcome.back"
    await message.answer(t(key, name=name), reply_markup=main_menu(t))


@router.message(Command("language"))
async def cmd_language(message: Message, state: FSMContext, user: User, t: Translator) -> None:
    await state.clear()
    await message.answer(t("language.choose"), reply_markup=language_kb(user.language_code))


@router.callback_query(NavCB.filter(F.action == "lang"))
async def cb_language(callback: CallbackQuery, user: User, t: Translator) -> None:
    await show(callback, t("language.choose"), language_kb(user.language_code))


@router.callback_query(LangCB.filter())
async def cb_set_language(
    callback: CallbackQuery, callback_data: LangCB, services: Services, user: User
) -> None:
    await services.users.set_language(user, callback_data.code)
    t = Translator(user.language_code)
    await callback.answer(t("language.changed"))
    if isinstance(callback.message, Message):
        await callback.message.answer(t("home"), reply_markup=main_menu(t))
