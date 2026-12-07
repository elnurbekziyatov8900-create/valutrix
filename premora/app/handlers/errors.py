"""Centralized error handling and last-resort fallbacks (no dead ends)."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import ExceptionTypeFilter
from aiogram.types import CallbackQuery, ErrorEvent, Message

from app.i18n import Translator
from app.keyboards.user import shop_kb
from app.logger import get_logger
from app.services.container import RequestState, Services
from app.services.errors import PremoraError

log = get_logger(__name__)
router = Router(name="errors")
fallback_router = Router(name="fallback")


async def _reply(event: ErrorEvent, text: str) -> None:
    update = event.update
    try:
        if update.callback_query:
            await update.callback_query.answer(text[:200], show_alert=True)
        elif update.message and update.message.chat.type == "private":
            await update.message.answer(text)
    except TelegramAPIError:
        log.warning("errors.reply_failed")


def _translator(request_state: RequestState | None) -> Translator:
    if request_state is not None and request_state.translator is not None:
        return request_state.translator
    return Translator("en")


@router.error(ExceptionTypeFilter(PremoraError))
async def on_domain_error(event: ErrorEvent, request_state: RequestState | None = None) -> None:
    exc = event.exception
    assert isinstance(exc, PremoraError)
    translator = _translator(request_state)
    log.info("domain_error", error=type(exc).__name__, detail=str(exc), update_id=event.update.update_id)
    await _reply(event, translator(exc.i18n_key, **exc.params))


@router.error()
async def on_unexpected_error(event: ErrorEvent, request_state: RequestState | None = None) -> None:
    log.error("unhandled_error", update_id=event.update.update_id, exc_info=event.exception)
    await _reply(event, _translator(request_state)("error.generic"))


@fallback_router.callback_query()
async def outdated_callback(callback: CallbackQuery, t: Translator) -> None:
    await callback.answer(t("system.outdated"), show_alert=False)


@fallback_router.message(F.chat.type == "private")
async def unknown_message(message: Message, services: Services, t: Translator) -> None:
    await message.answer(t("system.unknown"), reply_markup=shop_kb(t, services.ctx.settings.webapp_url))
