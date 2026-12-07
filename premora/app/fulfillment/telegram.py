"""Automatic delivery through official Bot API methods, paid from the bot's own Stars balance.

* ``giftPremiumSubscription`` — gifts Telegram Premium (3/6/12 months for 1000/1500/2500 Stars).
* ``sendGift`` — sends one of the gifts returned by ``getAvailableGifts``.

There is no Bot API method that transfers Telegram Stars to a user, so Stars products are delivered
manually (see ``ManualFulfillmentProvider``).
"""

from __future__ import annotations

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from app.database.models import DeliveryMethod, Order, OrderItem
from app.fulfillment.base import FulfillmentResult, FulfillmentStatus
from app.logger import get_logger
from app.services.product_service import PREMIUM_GIFT_STAR_COST

log = get_logger(__name__)
GIFT_TEXT = "Thank you for choosing PREMORA 👑"
# Orders that fail with this detail wait for the balance to be topped up (see BotStarsService).
LOW_BALANCE_PREFIX = "Bot Stars balance too low"


async def _bot_star_balance(bot: Bot) -> int | None:
    try:
        balance = await bot.get_my_star_balance()
    except TelegramAPIError as exc:
        log.warning("fulfillment.balance_check_failed", error=str(exc))
        return None
    return int(balance.amount)


class TelegramPremiumGiftProvider:
    method = DeliveryMethod.TELEGRAM_PREMIUM_GIFT

    def __init__(self, bot: Bot) -> None:
        self.bot = bot

    async def deliver(self, order: Order, item: OrderItem) -> FulfillmentResult:
        months = int(item.fulfillment_data.get("month_count", 0))
        cost = PREMIUM_GIFT_STAR_COST.get(months)
        if cost is None or order.recipient_user_id is None:
            return FulfillmentResult(FulfillmentStatus.FAILED, "Invalid premium configuration or recipient")
        balance = await _bot_star_balance(self.bot)
        if balance is not None and balance < cost:
            return FulfillmentResult(FulfillmentStatus.FAILED, f"{LOW_BALANCE_PREFIX} ({balance} < {cost})")
        try:
            ok = await self.bot.gift_premium_subscription(
                user_id=order.recipient_user_id, month_count=months, star_count=cost, text=GIFT_TEXT
            )
        except TelegramAPIError as exc:
            log.error("fulfillment.premium_failed", order=order.public_id, error=str(exc))
            return FulfillmentResult(FulfillmentStatus.FAILED, str(exc)[:500])
        if not ok:
            return FulfillmentResult(FulfillmentStatus.FAILED, "Telegram returned false")
        return FulfillmentResult(FulfillmentStatus.DELIVERED, f"Telegram Premium {months}m gifted")


class TelegramGiftProvider:
    method = DeliveryMethod.TELEGRAM_GIFT

    def __init__(self, bot: Bot) -> None:
        self.bot = bot

    async def deliver(self, order: Order, item: OrderItem) -> FulfillmentResult:
        gift_id = str(item.fulfillment_data.get("gift_id", ""))
        if not gift_id or order.recipient_user_id is None:
            return FulfillmentResult(FulfillmentStatus.FAILED, "Invalid gift configuration or recipient")
        cost = int(item.fulfillment_data.get("star_count", 0))
        balance = await _bot_star_balance(self.bot)
        if cost and balance is not None and balance < cost:
            return FulfillmentResult(FulfillmentStatus.FAILED, f"{LOW_BALANCE_PREFIX} ({balance} < {cost})")
        try:
            ok = await self.bot.send_gift(gift_id=gift_id, user_id=order.recipient_user_id, text=GIFT_TEXT)
        except TelegramAPIError as exc:
            log.error("fulfillment.gift_failed", order=order.public_id, error=str(exc))
            return FulfillmentResult(FulfillmentStatus.FAILED, str(exc)[:500])
        if not ok:
            return FulfillmentResult(FulfillmentStatus.FAILED, "Telegram returned false")
        return FulfillmentResult(FulfillmentStatus.DELIVERED, "Gift sent")
