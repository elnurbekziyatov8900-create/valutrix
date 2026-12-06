"""Safe message delivery to users and administrators (never raises on delivery problems)."""

from __future__ import annotations

from collections.abc import Iterable

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import InlineKeyboardMarkup

from app.logger import get_logger

log = get_logger(__name__)


class NotificationService:
    def __init__(self, bot: Bot, admin_ids: Iterable[int]) -> None:
        self.bot = bot
        self.admin_ids = list(admin_ids)

    async def to_user(
        self, user_id: int, text: str, reply_markup: InlineKeyboardMarkup | None = None
    ) -> bool:
        try:
            await self.bot.send_message(user_id, text, reply_markup=reply_markup)
            return True
        except TelegramForbiddenError:
            log.info("notify.user_blocked_bot", user_id=user_id)
        except TelegramRetryAfter as exc:
            log.warning("notify.rate_limited", user_id=user_id, retry_after=exc.retry_after)
        except TelegramAPIError as exc:
            log.warning("notify.failed", user_id=user_id, error=str(exc))
        return False

    async def to_admins(self, text: str, reply_markup: InlineKeyboardMarkup | None = None) -> int:
        sent = 0
        for admin_id in self.admin_ids:
            if await self.to_user(admin_id, text, reply_markup):
                sent += 1
        return sent

    async def copy_to_admins(self, from_chat_id: int, message_id: int) -> None:
        for admin_id in self.admin_ids:
            try:
                await self.bot.copy_message(admin_id, from_chat_id, message_id)
            except TelegramAPIError as exc:
                log.warning("notify.copy_failed", admin_id=admin_id, error=str(exc))
