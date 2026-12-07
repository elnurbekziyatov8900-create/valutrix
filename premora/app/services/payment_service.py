"""Wallet payments for orders, refunds, and reconciliation of legacy Telegram Stars payments.

Golden rules
------------
* An order becomes PAID only through an atomic wallet debit (the wallet is funded by verified
  top-ups: card transfer confirmed by an admin, Payme or Click).
* Orders and top-ups paid with Telegram Stars before the switch to so'm can still be refunded; their
  charges stay unique by ``telegram_payment_charge_id``.
* Lock order is always: user -> order -> payment, to avoid deadlocks between concurrent workers.
"""

from __future__ import annotations

from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import SHOP_CURRENCY
from app.database.models import (
    ActorType,
    Order,
    OrderStatus,
    Payment,
    PaymentMethod,
    PaymentPurpose,
    PaymentStatus,
    TransactionType,
    User,
    utcnow,
)
from app.database.models.enums import OPEN_ORDER_STATUSES
from app.database.repositories import CatalogRepository, OrderRepository, PaymentRepository, UserRepository
from app.logger import get_logger
from app.services.audit_service import AuditService
from app.services.discount_service import DiscountService
from app.services.errors import (
    NotFoundError,
    OrderExpiredError,
    OrderStateError,
    RefundError,
)
from app.services.order_service import transition
from app.services.product_service import ProductService
from app.services.referral_service import ReferralService
from app.services.wallet_service import WalletService
from app.utils.ids import new_payment_public_id

log = get_logger(__name__)

REFUNDABLE_ORDER_STATUSES = frozenset(
    {OrderStatus.PAID, OrderStatus.PROCESSING, OrderStatus.FAILED, OrderStatus.DELIVERED}
)


class PaymentGateway(Protocol):
    """Port to the Telegram Bot Payments API (implemented in ``telegram_gateway``): legacy Stars refunds."""

    async def refund(self, *, user_id: int, telegram_payment_charge_id: str) -> None: ...


class PaymentService:
    def __init__(
        self,
        session: AsyncSession,
        gateway: PaymentGateway,
        *,
        bot_username: str = "",
    ) -> None:
        self.session = session
        self.gateway = gateway
        self.users = UserRepository(session)
        self.orders = OrderRepository(session)
        self.payments = PaymentRepository(session)
        self.wallet = WalletService(session)
        self.bot_username = bot_username

    @staticmethod
    def _ensure_payable(order: Order) -> None:
        if order.status not in OPEN_ORDER_STATUSES:
            raise OrderStateError("order not payable")
        if order.expires_at is not None and order.expires_at <= utcnow():
            raise OrderExpiredError("order expired")

    async def _mark_order_paid(self, order: Order, user: User, method: PaymentMethod, paid: Payment) -> None:
        await self.session.flush()  # persist the SUCCEEDED payment before querying pending ones
        transition(order, OrderStatus.PAID)
        order.payment_method = method
        user.total_orders += 1
        user.total_spent += order.total_amount
        if order.discount_code_id is not None:
            await DiscountService(self.session).increment_usage(order.discount_code_id)
        for payment in await self.payments.list_pending_for_order(order.id):
            if payment.id != paid.id:
                payment.status = PaymentStatus.CANCELLED  # stale invoices for the same order
        variant_id = order.item.variant_id
        if variant_id is not None:
            variant = await CatalogRepository(self.session).get_variant(variant_id, for_update=True)
            if variant is not None and variant.stock is not None:
                variant.stock = max(0, variant.stock - 1)
        ReferralService(self.session, self.bot_username).record_purchase(order)

    # ======================================================================
    # Wallet payment
    # ======================================================================
    async def pay_with_wallet(self, order_public_id: str, user_id: int) -> Order:
        user = await self.users.get_for_update(user_id)
        if user is None:
            raise NotFoundError("user")
        order = await self.orders.get_by_public_id(order_public_id, for_update=True)
        if order is None or order.user_id != user_id:
            raise NotFoundError("order")
        self._ensure_payable(order)
        await ProductService(self.session).get_purchasable_variant(order.item.variant_id or 0)

        payment = Payment(
            public_id=new_payment_public_id(),
            user_id=user_id,
            order_id=order.id,
            purpose=PaymentPurpose.ORDER,
            method=PaymentMethod.WALLET,
            status=PaymentStatus.SUCCEEDED,
            amount=order.total_amount,
            currency=order.currency,
            paid_at=utcnow(),
        )
        self.session.add(payment)
        await self.session.flush()
        # Raises InsufficientBalanceError before anything is committed.
        self.wallet.debit(
            user,
            order.total_amount,
            type=TransactionType.PURCHASE,
            description=f"Order {order.public_id} paid from wallet",
            payment_id=payment.id,
            order_id=order.id,
            actor_id=user_id,
        )
        await self._mark_order_paid(order, user, PaymentMethod.WALLET, payment)
        await self.session.commit()
        log.info("payment.wallet_paid", order=order.public_id, amount=order.total_amount)
        return order

    # ======================================================================
    # Refunds
    # ======================================================================
    async def refund_order(self, order_public_id: str, *, actor_id: int, reason: str = "") -> Order:
        probe = await self.orders.get_by_public_id(order_public_id)
        if probe is None:
            raise NotFoundError("order")
        user = await self.users.get_for_update(probe.user_id)
        order = await self.orders.get_by_public_id(order_public_id, for_update=True)
        assert user is not None and order is not None
        if order.status not in REFUNDABLE_ORDER_STATUSES:
            raise RefundError("order not refundable", i18n_key="error.refund_not_allowed")
        payment = await self.payments.get_succeeded_for_order(order.id)
        if payment is None:
            raise RefundError("no successful payment", i18n_key="error.refund_not_allowed")

        if payment.method is PaymentMethod.TELEGRAM_STARS:
            if not payment.telegram_payment_charge_id:
                raise RefundError("missing charge id")
            try:
                await self.gateway.refund(
                    user_id=order.user_id, telegram_payment_charge_id=payment.telegram_payment_charge_id
                )
            except Exception as exc:
                await self.session.commit()  # nothing changed yet: release the locks
                log.error("refund.telegram_failed", order=order.public_id, error=str(exc))
                raise RefundError(str(exc)) from exc
            self.wallet.record_external(
                user,
                payment.amount,
                type=TransactionType.REFUND,
                description=f"Refund of order {order.public_id} to Telegram Stars",
                payment_id=payment.id,
                order_id=order.id,
                actor_type=ActorType.ADMIN,
                actor_id=actor_id,
            )
        else:
            if payment.currency != SHOP_CURRENCY:
                # e.g. a wallet payment in Stars from before the switch to so'm: the number means
                # something else now, so an admin settles it by hand instead.
                await self.session.commit()  # nothing changed yet: release the locks
                raise RefundError(
                    f"payment in {payment.currency} cannot go back to the so'm wallet",
                    i18n_key="error.refund_not_allowed",
                )
            self.wallet.credit(
                user,
                payment.amount,
                type=TransactionType.REFUND,
                description=f"Refund of order {order.public_id} to wallet",
                payment_id=payment.id,
                order_id=order.id,
                actor_type=ActorType.ADMIN,
                actor_id=actor_id,
            )
        self._book_refund(order, payment, user)
        AuditService(self.session).record(
            "order.refund",
            actor_id=actor_id,
            entity_type="order",
            entity_id=order.public_id,
            details={"amount": payment.amount, "method": payment.method.value, "reason": reason[:300]},
        )
        await self.session.commit()
        return order

    @staticmethod
    def _book_refund(order: Order, payment: Payment, user: User) -> None:
        now = utcnow()
        payment.status = PaymentStatus.REFUNDED
        payment.refunded_at = now
        transition(order, OrderStatus.REFUNDED, now)
        user.total_orders = max(0, user.total_orders - 1)
        user.total_spent = max(0, user.total_spent - order.total_amount)

    async def refund_topup(self, payment_public_id: str, *, actor_id: int) -> Payment:
        """Return an unspent wallet top-up to the user's Telegram Stars balance."""
        probe = await self._payment_by_public_id(payment_public_id)
        user = await self.users.get_for_update(probe.user_id)
        payment = await self.payments.get_by_payload(probe.invoice_payload or "", for_update=True)
        assert user is not None
        if (
            payment is None
            or payment.purpose is not PaymentPurpose.WALLET_TOPUP
            or payment.status is not PaymentStatus.SUCCEEDED
            or not payment.telegram_payment_charge_id
        ):
            raise RefundError("not refundable", i18n_key="error.refund_not_allowed")
        # Debit first (raises if the Stars were already spent), then call Telegram.
        self.wallet.debit(
            user,
            payment.amount,
            type=TransactionType.REFUND,
            description=f"Top-up {payment.public_id} refunded to Telegram Stars",
            payment_id=payment.id,
            actor_type=ActorType.ADMIN,
            actor_id=actor_id,
        )
        try:
            await self.gateway.refund(
                user_id=user.user_id, telegram_payment_charge_id=payment.telegram_payment_charge_id
            )
        except Exception as exc:
            await self.session.rollback()
            raise RefundError(str(exc)) from exc
        payment.status = PaymentStatus.REFUNDED
        payment.refunded_at = utcnow()
        AuditService(self.session).record(
            "payment.topup_refund",
            actor_id=actor_id,
            entity_type="payment",
            entity_id=payment.public_id,
            details={"amount": payment.amount},
        )
        await self.session.commit()
        return payment

    async def _payment_by_public_id(self, public_id: str) -> Payment:
        stmt = select(Payment).where(Payment.public_id == public_id)
        payment = (await self.session.execute(stmt)).scalar_one_or_none()
        if payment is None:
            raise NotFoundError("payment")
        return payment

    async def reconcile_refunded_payment(self, user_id: int, charge_id: str) -> Payment | None:
        """Handle Telegram's ``refunded_payment`` service message (idempotent)."""
        probe = await self.payments.get_by_charge_id(charge_id)
        if probe is None:
            log.warning("refund.reconcile_unknown", charge_id=charge_id)
            return None
        user = await self.users.get_for_update(probe.user_id)
        order = await self.orders.get(probe.order_id, for_update=True) if probe.order_id else None
        payment = await self.payments.get_by_charge_id(charge_id, for_update=True)
        assert user is not None and payment is not None
        if payment.status is PaymentStatus.REFUNDED:
            await self.session.commit()  # already reconciled: release the locks
            return payment
        if payment.purpose is PaymentPurpose.WALLET_TOPUP:
            # Refunded outside the bot: take back what is still in the wallet.
            take = min(user.balance, payment.amount)
            if take > 0:
                self.wallet.debit(
                    user,
                    take,
                    type=TransactionType.REFUND,
                    payment_id=payment.id,
                    description=f"Top-up {payment.public_id} refunded by Telegram",
                    actor_type=ActorType.SYSTEM,
                )
            payment.status = PaymentStatus.REFUNDED
            payment.refunded_at = utcnow()
        else:
            self.wallet.record_external(
                user,
                payment.amount,
                type=TransactionType.REFUND,
                payment_id=payment.id,
                order_id=order.id if order else None,
                description="Refund reported by Telegram",
            )
            if order is not None and order.status in REFUNDABLE_ORDER_STATUSES:
                self._book_refund(order, payment, user)
            else:
                payment.status = PaymentStatus.REFUNDED
                payment.refunded_at = utcnow()
        AuditService(self.session).record(
            "payment.refund_reconciled",
            actor_id=None,
            actor_type=ActorType.SYSTEM,
            entity_type="payment",
            entity_id=payment.public_id,
        )
        await self.session.commit()
        return payment
