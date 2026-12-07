"""Mini App checkout: price quotes and one-tap purchases paid from the so'm wallet."""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Order, OrderStatus
from app.services.discount_service import DiscountService, compute_discount
from app.services.errors import DiscountError, OrderStateError, PremoraError, ValidationError
from app.services.order_service import OrderService
from app.services.payment_service import PaymentService
from app.services.product_service import ProductService
from app.services.username_service import RecipientStatus, UsernameService

_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


@dataclass(slots=True)
class Quote:
    subtotal: int
    discount: int
    total: int
    promo_ok: bool | None = None
    promo_error: str | None = None


class PurchaseService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        orders: OrderService,
        payments: PaymentService,
        sales_enabled: bool = True,
    ) -> None:
        self.session = session
        self.orders = orders
        self.payments = payments
        self.sales_enabled = sales_enabled

    async def quote(self, user_id: int, variant_id: int, promo_code: str | None) -> Quote:
        """Read-only price check. A bad promo code never raises: it is reported in the quote."""
        variant = await ProductService(self.session).get_purchasable_variant(variant_id)
        subtotal = variant.price
        if not promo_code or not promo_code.strip():
            return Quote(subtotal, 0, subtotal)
        try:
            discount = await DiscountService(self.session).validate(
                promo_code, user_id=user_id, product_id=variant.product_id, subtotal=subtotal
            )
        except DiscountError as exc:
            return Quote(subtotal, 0, subtotal, promo_ok=False, promo_error=exc.i18n_key)
        amount = compute_discount(discount, subtotal)
        return Quote(subtotal, amount, subtotal - amount, promo_ok=True)

    async def buy(
        self,
        user_id: int,
        variant_id: int,
        *,
        recipient_username: str | None,
        promo_code: str | None,
        idempotency_key: str,
    ) -> Order:
        """Create the order for this checkout and pay it from the wallet.

        The same ``idempotency_key`` always maps to the same order, so a retried request never
        charges twice. A checkout that fails is cancelled; the client starts a new one with a new key.
        """
        if not _KEY_RE.match(idempotency_key):
            raise ValidationError("idempotency_key")
        recipient = None
        if recipient_username is not None and recipient_username.strip():
            recipient = await UsernameService(self.session).check(recipient_username)
            if recipient.status is RecipientStatus.INVALID:
                raise ValidationError("username", i18n_key="error.bad_username")

        order = await self.orders.create_order(
            user_id,
            variant_id,
            sales_enabled=self.sales_enabled,
            idempotency_key=f"app:{user_id}:{idempotency_key}",
        )
        if order.status is OrderStatus.CANCELLED:
            # This checkout failed (or expired) before: the client must start a new one.
            raise OrderStateError("checkout key already used")
        if order.status is not OrderStatus.PENDING:
            return order  # this checkout was already paid: never charge twice

        # The key may belong to a request still in flight: it must be the same request.
        gift = recipient is not None and recipient.user_id != user_id
        is_gift = order.recipient_user_id != user_id
        wants_promo = bool(promo_code and promo_code.strip())
        if (
            order.item.variant_id != variant_id
            or (is_gift and (not gift or order.recipient_username != recipient.username))  # type: ignore[union-attr]
            or (order.discount_code_id is not None and not wants_promo)
        ):
            raise OrderStateError("idempotency key reused for another request")

        try:
            if gift and not is_gift:
                assert recipient is not None
                if recipient.user_id is not None:
                    order = await self.orders.set_known_recipient(
                        order.public_id,
                        user_id,
                        recipient_user_id=recipient.user_id,
                        recipient_username=recipient.username,
                    )
                else:
                    order = await self.orders.set_recipient(order.public_id, user_id, recipient.username)
            if wants_promo and order.discount_code_id is None:
                assert promo_code is not None
                order = await self.orders.apply_discount(order.public_id, user_id, promo_code)
            return await self.payments.pay_with_wallet(order.public_id, user_id)
        except PremoraError:
            settled = await self._settle_failed(order.public_id, user_id)
            if settled is not None:
                return settled  # a parallel request with the same key paid it
            raise

    async def _settle_failed(self, public_id: str, user_id: int) -> Order | None:
        """After a failed step: return the order if another request already paid it, else cancel it.

        A failed checkout never stays PENDING (it would count against the open-order limit, and a
        later retry with the same key could pay for an old recipient or promo).
        """
        await self._discard_unsaved()
        order = await self.orders.orders.get_by_public_id(public_id, for_update=True)
        await self.session.commit()
        if order is None or order.status is OrderStatus.CANCELLED:
            return None
        if order.status is not OrderStatus.PENDING:
            return order
        try:
            await self.orders.cancel_order(public_id, user_id)
        except PremoraError:
            await self._discard_unsaved()
            order = await self.orders.orders.get_by_public_id(public_id, for_update=True)
            await self.session.commit()
            if order is not None and order.status not in (OrderStatus.PENDING, OrderStatus.CANCELLED):
                return order
        return None

    async def _discard_unsaved(self) -> None:
        """Drop half-made changes of a failed step. Every step validates before it writes, so this
        is normally a no-op; a full rollback is avoided because it would expire every loaded object."""
        if self.session.new or self.session.dirty or self.session.deleted:
            await self.session.rollback()
