"""Safe message delivery to users and administrators (never raises on delivery problems)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import BufferedInputFile, InlineKeyboardMarkup

from app.logger import get_logger

if TYPE_CHECKING:
    from app.database.models import Payment, User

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

    async def topup_for_review(self, payment: Payment, user: User, photo: BufferedInputFile) -> str | None:
        """Send a top-up receipt to every admin with review buttons; returns the stored file_id."""
        from app.database.models import PaymentMethod
        from app.keyboards.admin import topup_review_kb
        from app.payments import method_label
        from app.utils.text import esc, fmt_dt, money

        caption = (
            f"💳 <b>Top-up</b> <code>{payment.public_id}</code>\n"
            f"👤 {esc(user.display_name)} (<code>{user.user_id}</code>)\n"
            f"💰 <b>{money(payment.amount)}</b> · {method_label(payment.method)}\n"
            f"⏱ {fmt_dt(payment.created_at)}"
        )
        if payment.method is PaymentMethod.CLICK_QR:
            caption += (
                f"\n\n🔎 Find a payment of exactly <b>{money(payment.amount)}</b> in Click Business "
                "(around this time) before approving."
            )
        file_id: str | None = None
        for admin_id in self.admin_ids:
            try:
                message = await self.bot.send_photo(
                    admin_id, file_id or photo, caption=caption, reply_markup=topup_review_kb(payment.id)
                )
            except TelegramAPIError as exc:
                log.warning("notify.receipt_failed", admin_id=admin_id, error=str(exc))
                continue
            if file_id is None and message.photo:
                file_id = message.photo[-1].file_id
        return file_id
