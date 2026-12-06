"""Telegram Bot Payments API adapter for Telegram Stars (currency XTR)."""

from __future__ import annotations

from aiogram import Bot
from aiogram.types import LabeledPrice

from app.config import STARS_CURRENCY


class TelegramStarsGateway:
    def __init__(self, bot: Bot) -> None:
        self.bot = bot

    async def send_invoice(
        self, *, chat_id: int, title: str, description: str, payload: str, amount: int, label: str
    ) -> None:
        # For Telegram Stars the provider token is empty and exactly one price is allowed.
        await self.bot.send_invoice(
            chat_id=chat_id,
            title=title,
            description=description,
            payload=payload,
            currency=STARS_CURRENCY,
            prices=[LabeledPrice(label=label or title, amount=amount)],
            provider_token="",
        )

    async def refund(self, *, user_id: int, telegram_payment_charge_id: str) -> None:
        ok = await self.bot.refund_star_payment(
            user_id=user_id, telegram_payment_charge_id=telegram_payment_charge_id
        )
        if not ok:
            raise RuntimeError("refundStarPayment returned false")
