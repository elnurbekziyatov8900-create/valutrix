"""Telegram Bot Payments API adapter: refunds of legacy Telegram Stars payments."""

from __future__ import annotations

from aiogram import Bot


class TelegramStarsGateway:
    def __init__(self, bot: Bot) -> None:
        self.bot = bot

    async def refund(self, *, user_id: int, telegram_payment_charge_id: str) -> None:
        ok = await self.bot.refund_star_payment(
            user_id=user_id, telegram_payment_charge_id=telegram_payment_charge_id
        )
        if not ok:
            raise RuntimeError("refundStarPayment returned false")
