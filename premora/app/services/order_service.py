"""Order lifecycle: creation, discounts, recipients, cancellation, expiry, history."""

from __future__ import annotations

from datetime import datetime, timedelta
from enum import StrEnum

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import (
    ActorType,
    DeliveryMethod,
    Order,
    OrderItem,
    OrderStatus,
    PaymentStatus,
    utcnow,
)
from app.database.models.enums import (
    ACTIVE_ORDER_STATUSES,
    CANCELLED_ORDER_STATUSES,
    COMPLETED_ORDER_STATUSES,
    OPEN_ORDER_STATUSES,
)
from app.database.repositories import (
    CatalogRepository,
    OrderRepository,
    PaymentRepository,
    UserRepository,
)
from app.services.audit_service import AuditService
from app.services.discount_service import DiscountService, compute_discount
from app.services.errors import (
    NotFoundError,
    OrderExpiredError,
    OrderStateError,
    SalesDisabledError,
    TooManyOpenOrdersError,
    ValidationError,
)
from app.services.order_state import ensure_transition
from app.services.product_service import ProductService
from app.utils.ids import new_order_public_id
from app.utils.text import normalize_username


class OrderGroup(StrEnum):
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


GROUP_STATUSES = {
    OrderGroup.ACTIVE: ACTIVE_ORDER_STATUSES,
    OrderGroup.COMPLETED: COMPLETED_ORDER_STATUSES,
    OrderGroup.CANCELLED: CANCELLED_ORDER_STATUSES,
}

_TIMESTAMP_FOR_STATUS = {
    OrderStatus.PAID: "paid_at",
    OrderStatus.DELIVERED: "delivered_at",
    OrderStatus.CANCELLED: "cancelled_at",
    OrderStatus.REFUNDED: "refunded_at",
}


def transition(order: Order, target: OrderStatus, now: datetime | None = None) -> None:
    """Apply a validated status change and stamp the matching timestamp."""
    ensure_transition(order.status, target)
    order.status = target
    attr = _TIMESTAMP_FOR_STATUS.get(target)
    if attr:
        setattr(order, attr, now or utcnow())


class OrderService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        expiry_minutes: int = 30,
        max_open_orders: int = 5,
    ) -> None:
        self.session = session
        self.orders = OrderRepository(session)
        self.users = UserRepository(session)
        self.payments = PaymentRepository(session)
        self.expiry = timedelta(minutes=expiry_minutes)
        self.max_open_orders = max_open_orders

    # --- creation ------------------------------------------------------------
    async def create_order(
        self,
        user_id: int,
        variant_id: int,
        *,
        sales_enabled: bool = True,
        idempotency_key: str | None = None,
    ) -> Order:
        """Create (or reuse) a PENDING order for one product variant.

        The user row is locked so double taps on *Buy Now* never create two orders. With an explicit
        ``idempotency_key`` (Mini App checkout) the order for that key is returned instead of reusing
        any open order for the same variant.
        """
        if not sales_enabled:
            raise SalesDisabledError("sales disabled")
        user = await self.users.get_for_update(user_id)
        if user is None:
            raise NotFoundError("user")
        now = utcnow()
        if idempotency_key is not None:
            existing = await self.orders.get_by_idempotency_key(idempotency_key)
        else:
            existing = await self.orders.find_open_for_variant(user_id, variant_id, now)
        if existing is not None:
            await self.session.commit()
            return existing
        if await self.orders.count_open(user_id, now) >= self.max_open_orders:
            raise TooManyOpenOrdersError("too many open orders")

        variant = await ProductService(self.session).get_purchasable_variant(variant_id)
        product = variant.product
        order = Order(
            public_id=new_order_public_id(),
            user_id=user_id,
            status=OrderStatus.PENDING,
            currency=variant.currency,
            subtotal_amount=variant.price,
            discount_amount=0,
            total_amount=variant.price,
            referral_source_id=user.referral_source_id,
            referral_campaign_id=user.referral_campaign_id,
            recipient_user_id=user.user_id,
            recipient_username=user.username,
            expires_at=now + self.expiry,
            idempotency_key=idempotency_key or f"u{user_id}:v{variant_id}:{int(now.timestamp()) // 5}",
            items=[
                OrderItem(
                    product_id=product.id,
                    variant_id=variant.id,
                    product_name=product.name,
                    variant_name=variant.name,
                    quantity=variant.quantity,
                    units=1,
                    unit_price=variant.price,
                    total_price=variant.price,
                    delivery_method=product.delivery_method,
                    fulfillment_data=dict(variant.fulfillment_data or {}),
                )
            ],
        )
        try:
            # SAVEPOINT: a duplicate key only undoes this insert, not the caller's loaded objects.
            async with self.session.begin_nested():
                self.session.add(order)
        except IntegrityError:
            # Same idempotency key in the same 5s window: return the order created by the twin request.
            if idempotency_key is not None:
                again = await self.orders.get_by_idempotency_key(idempotency_key)
            else:
                again = await self.orders.find_open_for_variant(user_id, variant_id, utcnow())
            await self.session.commit()
            if again is None:
                raise
            return again
        await self.session.commit()
        return order

    # --- reads -----------------------------------------------------------------
    async def get_user_order(self, public_id: str, user_id: int, *, for_update: bool = False) -> Order:
        order = await self.orders.get_by_public_id(public_id, for_update=for_update)
        if order is None or order.user_id != user_id:
            raise NotFoundError("order")
        return order

    async def get_by_public_id(self, public_id: str) -> Order:
        order = await self.orders.get_by_public_id(public_id)
        if order is None:
            raise NotFoundError("order")
        return order

    async def list_user_orders(
        self, user_id: int, group: OrderGroup, *, page: int = 0, page_size: int = 6
    ) -> list[Order]:
        return await self.orders.list_for_user(
            user_id, GROUP_STATUSES[group], limit=page_size + 1, offset=page * page_size
        )

    async def list_recent_for_user(self, user_id: int, limit: int = 8) -> list[Order]:
        return await self.orders.list_for_user(user_id, None, limit=limit)

    async def admin_list(
        self, statuses: frozenset[OrderStatus] | None, *, page: int = 0, page_size: int = 8
    ) -> list[Order]:
        return await self.orders.list_by_status(statuses, limit=page_size + 1, offset=page * page_size)

    # --- checkout adjustments --------------------------------------------------
    async def _get_open_order(self, public_id: str, user_id: int) -> Order:
        order = await self.get_user_order(public_id, user_id, for_update=True)
        if order.status not in OPEN_ORDER_STATUSES:
            raise OrderStateError("order is not open")
        if order.expires_at is not None and order.expires_at <= utcnow():
            raise OrderExpiredError("expired")
        return order

    async def _invalidate_pending_payments(self, order: Order) -> None:
        """Amount/recipient changed: stale invoices must be rejected at pre-checkout."""
        for payment in await self.payments.list_pending_for_order(order.id):
            payment.status = PaymentStatus.CANCELLED
        if order.status is OrderStatus.WAITING_FOR_PAYMENT:
            transition(order, OrderStatus.PENDING)

    async def apply_discount(self, public_id: str, user_id: int, code: str) -> Order:
        order = await self._get_open_order(public_id, user_id)
        discount = await DiscountService(self.session).validate(
            code, user_id=user_id, product_id=order.item.product_id, subtotal=order.subtotal_amount
        )
        order.discount_code_id = discount.id
        order.discount_amount = compute_discount(discount, order.subtotal_amount)
        order.total_amount = order.subtotal_amount - order.discount_amount
        await self._invalidate_pending_payments(order)
        await self.session.commit()
        return order

    async def remove_discount(self, public_id: str, user_id: int) -> Order:
        order = await self._get_open_order(public_id, user_id)
        order.discount_code_id = None
        order.discount_amount = 0
        order.total_amount = order.subtotal_amount
        await self._invalidate_pending_payments(order)
        await self.session.commit()
        return order

    async def set_known_recipient(
        self, public_id: str, user_id: int, *, recipient_user_id: int, recipient_username: str | None
    ) -> Order:
        """Gift to a PREMORA user: their user_id is known, so automatic delivery stays possible."""
        order = await self._get_open_order(public_id, user_id)
        order.recipient_user_id = recipient_user_id
        order.recipient_username = recipient_username
        if order.item.product_id is not None:
            product = await CatalogRepository(self.session).get_product(order.item.product_id)
            if product is not None:
                order.item.delivery_method = product.delivery_method
        await self._invalidate_pending_payments(order)
        await self.session.commit()
        return order

    async def set_recipient(self, public_id: str, user_id: int, username: str | None) -> Order:
        """Send the product to another Telegram account (manual fulfillment only)."""
        order = await self._get_open_order(public_id, user_id)
        if username is None:
            buyer = await self.users.get(user_id)
            order.recipient_user_id = user_id
            order.recipient_username = buyer.username if buyer else None
        else:
            clean = normalize_username(username)
            if clean is None:
                raise ValidationError("username", i18n_key="error.bad_username")
            order.recipient_username = clean
            order.recipient_user_id = None
        # Automatic providers deliver to a user id; another recipient needs manual delivery.
        if order.recipient_user_id is None:
            order.item.delivery_method = DeliveryMethod.MANUAL
        elif order.item.product_id is not None:
            product = await CatalogRepository(self.session).get_product(order.item.product_id)
            if product is not None:
                order.item.delivery_method = product.delivery_method
        await self._invalidate_pending_payments(order)
        await self.session.commit()
        return order

    # --- cancellation / expiry ----------------------------------------------------
    async def cancel_order(self, public_id: str, user_id: int) -> Order:
        order = await self.get_user_order(public_id, user_id, for_update=True)
        if order.status not in OPEN_ORDER_STATUSES:
            raise OrderStateError("cannot cancel")
        await self._cancel(order)
        AuditService(self.session).record(
            "order.cancel",
            actor_id=user_id,
            actor_type=ActorType.USER,
            entity_type="order",
            entity_id=order.public_id,
        )
        await self.session.commit()
        return order

    async def _cancel(self, order: Order) -> None:
        for payment in await self.payments.list_pending_for_order(order.id):
            payment.status = PaymentStatus.CANCELLED
        transition(order, OrderStatus.CANCELLED)

    async def expire_stale_orders(self) -> list[Order]:
        """Cancel unpaid orders past ``expires_at``. Safe to run on several workers (SKIP LOCKED)."""
        expired = await self.orders.list_expired(utcnow())
        for order in expired:
            await self._cancel(order)
        if expired:
            AuditService(self.session).record(
                "order.expire",
                actor_id=None,
                actor_type=ActorType.SYSTEM,
                entity_type="order",
                details={"orders": [o.public_id for o in expired]},
            )
        await self.session.commit()
        return expired

    # --- admin ---------------------------------------------------------------------
    async def add_note(self, public_id: str, note: str, *, actor_id: int) -> Order:
        order = await self.get_by_public_id(public_id)
        stamp = utcnow().strftime("%Y-%m-%d %H:%M")
        line = f"[{stamp}] {actor_id}: {note.strip()[:500]}"
        order.internal_note = f"{order.internal_note}\n{line}" if order.internal_note else line
        AuditService(self.session).record(
            "order.note",
            actor_id=actor_id,
            entity_type="order",
            entity_id=order.public_id,
            details={"note": note[:500]},
        )
        await self.session.commit()
        return order
