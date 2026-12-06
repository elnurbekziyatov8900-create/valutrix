"""Runs delivery for paid orders through the pluggable provider registry.

DELIVERED is set only when a provider confirmed delivery or an administrator marked it manually.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import ActorType, Order, OrderStatus, utcnow
from app.database.repositories import OrderRepository
from app.fulfillment import FulfillmentRegistry, FulfillmentResult, FulfillmentStatus
from app.logger import get_logger
from app.services.audit_service import AuditService
from app.services.errors import NotFoundError, OrderStateError
from app.services.order_service import transition

log = get_logger(__name__)


@dataclass(slots=True)
class FulfillmentOutcome:
    order: Order
    result: FulfillmentResult


class FulfillmentService:
    def __init__(self, session: AsyncSession, registry: FulfillmentRegistry) -> None:
        self.session = session
        self.registry = registry
        self.orders = OrderRepository(session)

    async def fulfill(self, order_id: int, *, auto_enabled: bool) -> FulfillmentOutcome | None:
        order = await self.orders.get(order_id, for_update=True)
        if order is None:
            raise NotFoundError("order")
        if order.status not in (OrderStatus.PAID, OrderStatus.FAILED):
            await self.session.commit()  # nothing changed: just release the row lock
            return None  # already being handled (idempotent)
        transition(order, OrderStatus.PROCESSING)
        order.fulfillment_attempts += 1
        order.fulfillment_error = None
        await self.session.commit()

        item = order.item
        provider = self.registry.resolve(order, item, auto_enabled=auto_enabled)
        try:
            result = await provider.deliver(order, item)
        except Exception as exc:  # a provider bug must never lose the order
            log.exception("fulfillment.provider_crashed", order=order.public_id)
            result = FulfillmentResult(FulfillmentStatus.FAILED, f"provider error: {exc}"[:500])

        order = await self.orders.get(order_id, for_update=True)
        assert order is not None
        if order.status is not OrderStatus.PROCESSING:
            # Changed meanwhile (e.g. refunded by an admin) — keep the newer state.
            await self.session.commit()  # nothing changed: release the lock without expiring objects
            return FulfillmentOutcome(order, result)
        if result.status is FulfillmentStatus.DELIVERED:
            transition(order, OrderStatus.DELIVERED)
        elif result.status is FulfillmentStatus.FAILED:
            transition(order, OrderStatus.FAILED)
            order.fulfillment_error = result.detail
        AuditService(self.session).record(
            "order.fulfillment",
            actor_id=None,
            actor_type=ActorType.SYSTEM,
            entity_type="order",
            entity_id=order.public_id,
            details={"result": result.status.value, "detail": result.detail},
        )
        await self.session.commit()
        log.info("fulfillment.done", order=order.public_id, result=result.status.value)
        return FulfillmentOutcome(order, result)

    async def mark_delivered(self, public_id: str, *, actor_id: int) -> Order:
        order = await self.orders.get_by_public_id(public_id, for_update=True)
        if order is None:
            raise NotFoundError("order")
        if order.status is OrderStatus.PAID:
            transition(order, OrderStatus.PROCESSING)
        if order.status not in (OrderStatus.PROCESSING, OrderStatus.FAILED):
            raise OrderStateError("cannot mark delivered")
        transition(order, OrderStatus.DELIVERED, utcnow())
        order.fulfillment_error = None
        AuditService(self.session).record(
            "order.mark_delivered", actor_id=actor_id, entity_type="order", entity_id=public_id
        )
        await self.session.commit()
        return order

    async def mark_failed(self, public_id: str, reason: str, *, actor_id: int) -> Order:
        order = await self.orders.get_by_public_id(public_id, for_update=True)
        if order is None:
            raise NotFoundError("order")
        if order.status is OrderStatus.PAID:
            transition(order, OrderStatus.PROCESSING)
        transition(order, OrderStatus.FAILED)
        order.fulfillment_error = reason[:500]
        AuditService(self.session).record(
            "order.mark_failed",
            actor_id=actor_id,
            entity_type="order",
            entity_id=public_id,
            details={"reason": reason[:500]},
        )
        await self.session.commit()
        return order
