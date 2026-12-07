"""The bot's own Telegram Stars balance, which pays for automatic Premium and gift delivery.

* An administrator funds it by paying a Stars invoice the bot sends them (``fund_payload``).
* Orders that failed only because the balance was too low wait, and are delivered again once the
  balance allows: right after a funding payment, and from :class:`BotStarsWatch`.
* :class:`BotStarsWatch` also tells the administrators once each time the balance drops below what
  one 12-month Premium gift costs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardMarkup, LabeledPrice
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import DeliveryMethod, Order, OrderStatus
from app.fulfillment import FulfillmentStatus
from app.fulfillment.telegram import LOW_BALANCE_PREFIX
from app.keyboards.admin import btn, rows
from app.logger import get_logger
from app.services.audit_service import AuditService
from app.services.product_service import PREMIUM_GIFT_STAR_COST
from app.utils.text import stars

if TYPE_CHECKING:
    from app.services.container import AppContext

log = get_logger(__name__)

PAYLOAD_PREFIX = "botstars:"
FUND_PRESETS = (1000, 2500, 5000, 10000)
MAX_FUND = 100_000
# Below this the bot cannot gift even one 12-month Premium subscription.
ALERT_BELOW = max(PREMIUM_GIFT_STAR_COST.values())
RETRY_BATCH = 50


def fund_payload(admin_id: int) -> str:
    return f"{PAYLOAD_PREFIX}{admin_id}"


def is_fund_payload(payload: str) -> bool:
    return payload.startswith(PAYLOAD_PREFIX)


def accept_fund_payment(ctx: AppContext, user_id: int, currency: str, amount: int, payload: str) -> bool:
    """Pre-checkout rule: only an administrator, paying their own funding invoice, in Stars."""
    return (
        ctx.settings.is_admin(user_id)
        and payload == fund_payload(user_id)
        and currency == "XTR"
        and 0 < amount <= MAX_FUND
    )


def fund_kb() -> InlineKeyboardMarkup:
    presets = [btn(f"⭐ {stars(a)}", "settings", "stars_pay", id=a) for a in FUND_PRESETS]
    return rows(presets[:2], presets[2:], [btn("⚙️ Settings", "settings")])


def star_cost(order: Order) -> int:
    item = order.item
    if item.delivery_method is DeliveryMethod.TELEGRAM_PREMIUM_GIFT:
        return PREMIUM_GIFT_STAR_COST.get(int(item.fulfillment_data.get("month_count", 0)), 0)
    return int(item.fulfillment_data.get("star_count", 0))


class BotStarsService:
    def __init__(self, session: AsyncSession, ctx: AppContext) -> None:
        self.session = session
        self.ctx = ctx

    async def balance(self) -> int | None:
        try:
            return int((await self.ctx.bot.get_my_star_balance()).amount)
        except TelegramAPIError as exc:
            log.warning("bot_stars.balance_failed", error=str(exc))
            return None

    async def send_fund_invoice(self, admin_id: int, amount: int) -> None:
        await self.ctx.bot.send_invoice(
            chat_id=admin_id,
            title="Bot Stars balance",
            description=(
                f"Adds {stars(amount)} to @{self.ctx.settings.bot_username}'s own balance. "
                "It pays for automatic Telegram Premium and gift delivery."
            ),
            payload=fund_payload(admin_id),
            currency="XTR",
            prices=[LabeledPrice(label=stars(amount), amount=amount)],
        )

    async def record_funding(self, admin_id: int, amount: int, charge_id: str) -> None:
        AuditService(self.session).record(
            "bot_stars.fund",
            actor_id=admin_id,
            entity_type="bot",
            entity_id="stars",
            details={"amount": amount, "charge_id": charge_id},
        )
        await self.session.commit()
        log.info("bot_stars.funded", admin=admin_id, amount=amount)

    async def waiting_orders(self) -> list[Order]:
        """Orders whose automatic delivery failed only for want of Stars, oldest first."""
        stmt = (
            select(Order)
            .where(
                Order.status == OrderStatus.FAILED,
                Order.fulfillment_error.startswith(LOW_BALANCE_PREFIX),
            )
            .order_by(Order.id)
            .limit(RETRY_BATCH)
            .execution_options(populate_existing=True)
        )
        return list((await self.session.execute(stmt)).scalars())

    async def retry_waiting(self) -> int:
        """Deliver waiting orders while the balance covers the next one; returns how many were delivered."""
        from app.services.container import Services

        services = Services(self.session, self.ctx)
        if not await services.config.get("auto_fulfillment"):
            return 0
        delivered = 0
        for order in await self.waiting_orders():
            balance = await self.balance()
            if balance is None or balance < star_cost(order):
                break  # nothing will succeed until the balance grows: message nobody
            user = await services.users.get(order.user_id)
            if user is None:
                continue
            status = await services.checkout.run_fulfillment(order, user, auto_enabled=True)
            if status is not FulfillmentStatus.DELIVERED:
                break
            delivered += 1
        if delivered:
            log.info("bot_stars.retried", delivered=delivered)
        return delivered


class BotStarsWatch:
    """Periodic check: low-balance alert (once per low spell) and delivery of waiting orders."""

    def __init__(self) -> None:
        self.alerted = False

    async def check(self, ctx: AppContext) -> None:
        from app.services.container import Services

        async with ctx.session_factory() as session:
            services = Services(session, ctx)
            if not await services.config.get("auto_fulfillment"):
                self.alerted = False
                return
            bot_stars = BotStarsService(session, ctx)
            balance = await bot_stars.balance()
            if balance is None:
                return
            if balance < ALERT_BELOW:
                if not self.alerted:
                    self.alerted = True
                    await ctx.notifier.to_admins(
                        f"⚠️ <b>Bot Stars balance is low</b>: {stars(balance)}\n"
                        f"One 12-month Premium gift needs {stars(ALERT_BELOW)}. Orders that cannot be "
                        "delivered wait and go out automatically once the balance is topped up.",
                        fund_kb(),
                    )
            else:
                self.alerted = False
            await bot_stars.retry_waiting()
