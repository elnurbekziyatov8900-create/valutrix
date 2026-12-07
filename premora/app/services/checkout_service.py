"""Post-payment orchestration shared by every payment path (Stars invoice and wallet)."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Order, User
from app.fulfillment import FulfillmentRegistry, FulfillmentStatus
from app.i18n import Translator
from app.keyboards.admin import order_admin_kb
from app.keyboards.user import order_notice_kb
from app.services.fulfillment_service import FulfillmentService
from app.services.notification_service import NotificationService
from app.utils.text import esc, money


class CheckoutService:
    def __init__(
        self,
        session: AsyncSession,
        registry: FulfillmentRegistry,
        notifier: NotificationService,
        webapp_url: str | None = None,
    ) -> None:
        self.session = session
        self.registry = registry
        self.notifier = notifier
        self.webapp_url = webapp_url

    async def after_order_paid(self, order: Order, user: User, *, auto_enabled: bool) -> None:
        t = Translator(user.language_code)
        await self.notifier.to_user(
            user.user_id, t("payment.order_paid", order_id=order.public_id, amount=money(order.total_amount))
        )
        await self.run_fulfillment(order, user, auto_enabled=auto_enabled)

    async def run_fulfillment(
        self, order: Order, user: User, *, auto_enabled: bool
    ) -> FulfillmentStatus | None:
        """Deliver (or queue) a paid order and tell the customer and admins what happened."""
        t = Translator(user.language_code)
        outcome = await FulfillmentService(self.session, self.registry).fulfill(
            order.id, auto_enabled=auto_enabled
        )
        if outcome is None:
            return None
        order, result = outcome.order, outcome.result
        item = order.item
        recipient = (
            f"@{order.recipient_username}" if order.recipient_username else str(order.recipient_user_id)
        )
        summary = (
            f"🆔 <code>{order.public_id}</code> · {esc(item.product_name)} — {esc(item.variant_name)}\n"
            f"💰 {money(order.total_amount)} · 👤 {esc(user.display_name)} (<code>{user.user_id}</code>)\n"
            f"🎯 Recipient: {esc(recipient)}"
        )
        if result.status is FulfillmentStatus.DELIVERED:
            await self.notifier.to_user(
                user.user_id,
                t(
                    "fulfillment.delivered",
                    order_id=order.public_id,
                    product=esc(item.product_name),
                    variant=esc(item.variant_name),
                ),
                order_notice_kb(t, order.public_id, self.webapp_url),
            )
            await self.notifier.to_admins(f"✅ <b>Auto-delivered</b>\n{summary}")
        elif result.status is FulfillmentStatus.MANUAL:
            await self.notifier.to_user(
                user.user_id,
                t("fulfillment.manual", order_id=order.public_id),
                order_notice_kb(t, order.public_id, self.webapp_url),
            )
            await self.notifier.to_admins(
                f"🛎 <b>New order — manual fulfillment required</b>\n{summary}", order_admin_kb(order)
            )
        else:
            # The customer only sees "in progress": an operator finishes the delivery by hand.
            await self.notifier.to_user(
                user.user_id,
                t("fulfillment.manual", order_id=order.public_id),
                order_notice_kb(t, order.public_id, self.webapp_url),
            )
            await self.notifier.to_admins(
                f"⚠️ <b>Delivery failed</b>\n{summary}\n❗ {esc(result.detail)}", order_admin_kb(order)
            )
        return result.status
