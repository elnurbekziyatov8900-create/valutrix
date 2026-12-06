from __future__ import annotations

from app.database.models import DeliveryMethod, Order, OrderItem
from app.fulfillment.base import FulfillmentResult, FulfillmentStatus


class ManualFulfillmentProvider:
    """Queues the order for an administrator (e.g. Telegram Stars bought via Fragment)."""

    method = DeliveryMethod.MANUAL

    async def deliver(self, order: Order, item: OrderItem) -> FulfillmentResult:
        return FulfillmentResult(
            FulfillmentStatus.MANUAL, "Waiting for manual fulfillment by an administrator"
        )
