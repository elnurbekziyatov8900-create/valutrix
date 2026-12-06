from __future__ import annotations

from app.database.models import DeliveryMethod, Order, OrderItem
from app.fulfillment.base import FulfillmentProvider
from app.fulfillment.manual import ManualFulfillmentProvider


class FulfillmentRegistry:
    """Maps a delivery method to a provider; falls back to manual delivery when automation is off."""

    def __init__(self, providers: list[FulfillmentProvider] | None = None) -> None:
        self.manual = ManualFulfillmentProvider()
        self._providers: dict[DeliveryMethod, FulfillmentProvider] = {p.method: p for p in (providers or [])}

    def register(self, provider: FulfillmentProvider) -> None:
        self._providers[provider.method] = provider

    def resolve(self, order: Order, item: OrderItem, *, auto_enabled: bool) -> FulfillmentProvider:
        if item.delivery_method is DeliveryMethod.MANUAL or not auto_enabled:
            return self.manual
        if order.recipient_user_id is None:
            return self.manual
        return self._providers.get(item.delivery_method, self.manual)
