"""/start: a banner with the welcome text and a button that opens the shop (the Mini App)."""

from __future__ import annotations

from pathlib import Path

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message, ReplyKeyboardRemove

from app.database.models import User
from app.handlers.common import show
from app.handlers.support import send_support_home
from app.i18n import Translator
from app.keyboards.callbacks import LangCB, NavCB
from app.keyboards.user import language_kb, shop_kb
from app.services.container import Services
from app.utils.text import esc

router = Router(name="start")
router.message.filter(F.chat.type == "private")

BANNER_PATH = Path(__file__).resolve().parent.parent / "assets" / "banner.jpg"
SUPPORT_PAYLOAD = "support"  # t.me/<bot>?start=support, used by the Mini App


async def send_shop_home(message: Message, services: Services, user: User, t: Translator, key: str) -> None:
    """The banner photo with the welcome text and the shop keyboard."""
    banner = await services.config.get("welcome_banner")
    photo: str | FSInputFile = banner if isinstance(banner, str) and banner else FSInputFile(BANNER_PATH)
    await message.answer_photo(
        photo,
        caption=t(key, name=esc(user.first_name or user.display_name)),
        reply_markup=shop_kb(t, services.ctx.settings.webapp_url),
    )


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
    if command.args == SUPPORT_PAYLOAD:
        # The Mini App's "Yordam" button: straight to support, no referral attribution.
        await send_support_home(message, services, t, "support.title")
        return
    if command.args:
        await services.referrals.attribute(user, is_new=is_new_user, payload=command.args)
        await services.session.commit()
    if not is_new_user:
        # Returning users may still have the old reply-keyboard menu: take it away once.
        await message.answer("✨", reply_markup=ReplyKeyboardRemove())
    await send_shop_home(message, services, user, t, "welcome.new" if is_new_user else "welcome.back")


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
        await send_shop_home(callback.message, services, user, t, "welcome.back")
