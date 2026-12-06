"""Rendering helpers shared by handlers: edit-in-place navigation without clutter."""

from __future__ import annotations

import contextlib

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from app.logger import get_logger

log = get_logger(__name__)


async def show(
    event: Message | CallbackQuery,
    text: str,
    markup: InlineKeyboardMarkup | None = None,
    *,
    photo: str | None = None,
) -> None:
    """Show a screen. Callbacks edit the current message; photo<->text switches re-send it."""
    if isinstance(event, Message):
        if photo:
            await event.answer_photo(photo, caption=text, reply_markup=markup)
        else:
            await event.answer(text, reply_markup=markup)
        return

    message = event.message
    if not isinstance(message, Message):
        await event.answer()
        return
    has_media = bool(message.photo)
    try:
        if photo is None and not has_media:
            await message.edit_text(text, reply_markup=markup)
        elif photo is not None and has_media:
            await message.edit_caption(caption=text, reply_markup=markup)
        else:
            await _resend(message, text, markup, photo)
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc):
            log.info("show.fallback_resend", error=str(exc))
            await _resend(message, text, markup, photo)
    await event.answer()


async def _resend(
    message: Message, text: str, markup: InlineKeyboardMarkup | None, photo: str | None
) -> None:
    with contextlib.suppress(TelegramBadRequest):
        await message.delete()
    if photo:
        await message.answer_photo(photo, caption=text, reply_markup=markup)
    else:
        await message.answer(text, reply_markup=markup)
