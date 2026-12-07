"""Mini App checkout: price quotes and one-tap purchases paid from the so'm wallet."""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Order, OrderStatus
from app.services.discount_service import DiscountService, compute_discount
from app.services.errors import DiscountError, ValidationError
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
        charges twice. ``InsufficientBalanceError`` leaves the order PENDING for a later retry.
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
        if order.status is not OrderStatus.PENDING:
            return order  # this checkout was already paid (or expired/cancelled): never charge twice

        if recipient is not None and recipient.user_id != user_id:
            if recipient.user_id is not None:
                order = await self.orders.set_known_recipient(
                    order.public_id,
                    user_id,
                    recipient_user_id=recipient.user_id,
                    recipient_username=recipient.username,
                )
            else:
                order = await self.orders.set_recipient(order.public_id, user_id, recipient.username)
        if promo_code and promo_code.strip() and order.discount_code_id is None:
            order = await self.orders.apply_discount(order.public_id, user_id, promo_code)
        return await self.payments.pay_with_wallet(order.public_id, user_id)
