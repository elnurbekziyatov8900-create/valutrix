"""Telegram Stars (XTR) payments, wallet payments, refunds and reconciliation.

Golden rules
------------
* An order becomes PAID only after a verified ``successful_payment`` update (or an atomic wallet debit).
* Every successful charge is stored with its unique ``telegram_payment_charge_id``; the same charge is
  never processed twice (lookup + UNIQUE constraint).
* Money that cannot be matched to a payable order is refunded automatically (or, if the refund call
  fails, credited to the wallet) — it is never silently kept.
* Lock order is always: user -> order -> payment, to avoid deadlocks between concurrent workers.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import STARS_CURRENCY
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
    PaymentVerificationError,
    RefundError,
    ValidationError,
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
    """Port to the Telegram Bot Payments API (implemented in ``telegram_gateway``)."""

    async def send_invoice(
        self, *, chat_id: int, title: str, description: str, payload: str, amount: int, label: str
    ) -> None: ...

    async def refund(self, *, user_id: int, telegram_payment_charge_id: str) -> None: ...


@dataclass(slots=True, frozen=True)
class SuccessfulPaymentData:
    """The fields of Telegram's ``SuccessfulPayment`` we rely on."""

    currency: str
    total_amount: int
    invoice_payload: str
    telegram_payment_charge_id: str
    provider_payment_charge_id: str | None = None


class OutcomeKind(StrEnum):
    ORDER_PAID = "ORDER_PAID"
    TOPUP_CREDITED = "TOPUP_CREDITED"
    DUPLICATE = "DUPLICATE"
    AUTO_REFUNDED = "AUTO_REFUNDED"
    CREDITED_TO_WALLET = "CREDITED_TO_WALLET"


@dataclass(slots=True)
class PaymentOutcome:
    kind: OutcomeKind
    payment: Payment | None = None
    order: Order | None = None
    amount: int = 0
    reason: str | None = None


@dataclass(slots=True, frozen=True)
class InvoiceInfo:
    payment_public_id: str
    amount: int


class PaymentService:
    def __init__(
        self,
        session: AsyncSession,
        gateway: PaymentGateway,
        *,
        bot_username: str = "",
        topup_options: list[int] | None = None,
        max_topup: int = 100_000,
    ) -> None:
        self.session = session
        self.gateway = gateway
        self.users = UserRepository(session)
        self.orders = OrderRepository(session)
        self.payments = PaymentRepository(session)
        self.wallet = WalletService(session)
        self.bot_username = bot_username
        self.topup_options = topup_options or []
        self.max_topup = max_topup

    # ======================================================================
    # Invoices
    # ======================================================================
    async def create_order_invoice(self, order_public_id: str, user_id: int) -> InvoiceInfo:
        """Prepare (or reuse) a PENDING Stars payment for the order and send the invoice."""
        user = await self.users.get_for_update(user_id)
        if user is None:
            raise NotFoundError("user")
        order = await self.orders.get_by_public_id(order_public_id, for_update=True)
        if order is None or order.user_id != user_id:
            raise NotFoundError("order")
        self._ensure_payable(order)
        await ProductService(self.session).get_purchasable_variant(order.item.variant_id or 0)

        payment = next(
            (
                p
                for p in await self.payments.list_pending_for_order(order.id)
                if p.method is PaymentMethod.TELEGRAM_STARS and p.amount == order.total_amount
            ),
            None,
        )
        if payment is None:
            public_id = new_payment_public_id()
            payment = Payment(
                public_id=public_id,
                user_id=user_id,
                order_id=order.id,
                purpose=PaymentPurpose.ORDER,
                method=PaymentMethod.TELEGRAM_STARS,
                status=PaymentStatus.PENDING,
                amount=order.total_amount,
                currency=STARS_CURRENCY,
                invoice_payload=public_id,
            )
            self.session.add(payment)
        if order.status is OrderStatus.PENDING:
            transition(order, OrderStatus.WAITING_FOR_PAYMENT)
        order.payment_method = PaymentMethod.TELEGRAM_STARS
        await self.session.commit()

        item = order.item
        await self.gateway.send_invoice(
            chat_id=user_id,
            title=f"PREMORA · {item.product_name}"[:32],
            description=f"{item.product_name} — {item.variant_name}. Order {order.public_id}"[:255],
            payload=payment.invoice_payload or payment.public_id,
            amount=order.total_amount,
            label=item.variant_name[:32],
        )
        return InvoiceInfo(payment.public_id, order.total_amount)

    async def create_topup_invoice(self, user_id: int, amount: int) -> InvoiceInfo:
        if amount not in self.topup_options or not 0 < amount <= self.max_topup:
            raise ValidationError("amount", i18n_key="error.bad_amount")
        public_id = new_payment_public_id()
        payment = Payment(
            public_id=public_id,
            user_id=user_id,
            purpose=PaymentPurpose.WALLET_TOPUP,
            method=PaymentMethod.TELEGRAM_STARS,
            status=PaymentStatus.PENDING,
            amount=amount,
            currency=STARS_CURRENCY,
            invoice_payload=public_id,
        )
        self.session.add(payment)
        await self.session.commit()
        await self.gateway.send_invoice(
            chat_id=user_id,
            title="PREMORA Wallet",
            description=f"Wallet top-up: {amount} Stars",
            payload=public_id,
            amount=amount,
            label="Wallet top-up",
        )
        return InvoiceInfo(public_id, amount)

    @staticmethod
    def _ensure_payable(order: Order) -> None:
        if order.status not in OPEN_ORDER_STATUSES:
            raise OrderStateError("order not payable")
        if order.expires_at is not None and order.expires_at <= utcnow():
            raise OrderExpiredError("order expired")

    # ======================================================================
    # Pre-checkout (must answer within 10 seconds — read-only, single round trips)
    # ======================================================================
    async def validate_pre_checkout(
        self, *, user_id: int, payload: str, currency: str, total_amount: int
    ) -> str | None:
        """Return ``None`` if the payment may proceed, otherwise an i18n error key."""
        payment = await self.payments.get_by_payload(payload)
        if payment is None or payment.user_id != user_id:
            return "error.payment_unknown"
        if payment.status is not PaymentStatus.PENDING:
            return "error.payment_not_pending"
        if currency != STARS_CURRENCY or payment.currency != currency or payment.amount != total_amount:
            return "error.payment_mismatch"
        if payment.purpose is PaymentPurpose.WALLET_TOPUP:
            return None
        if payment.order_id is None:
            return "error.payment_unknown"
        order = await self.orders.get(payment.order_id)
        if order is None or order.status not in OPEN_ORDER_STATUSES:
            return "error.order_state"
        if order.expires_at is not None and order.expires_at <= utcnow():
            return "error.order_expired"
        if order.total_amount != total_amount:
            return "error.payment_mismatch"
        variant = await CatalogRepository(self.session).get_variant(order.item.variant_id or 0)
        if (
            variant is None
            or not variant.is_active
            or not variant.product.is_available
            or not variant.in_stock
        ):
            return "error.product_unavailable"
        return None

    # ======================================================================
    # successful_payment
    # ======================================================================
    async def process_successful_payment(self, user_id: int, data: SuccessfulPaymentData) -> PaymentOutcome:
        """Idempotently book a verified Telegram Stars payment."""
        already = await self.payments.get_by_charge_id(data.telegram_payment_charge_id)
        if already is not None:
            log.info("payment.duplicate", charge_id=data.telegram_payment_charge_id)
            return PaymentOutcome(OutcomeKind.DUPLICATE, payment=already, amount=data.total_amount)

        probe = await self.payments.get_by_payload(data.invoice_payload)
        # Lock order: user -> order -> payment.
        user = await self.users.get_for_update(user_id)
        if user is None:
            raise PaymentVerificationError("unknown user")
        order: Order | None = None
        if probe is not None and probe.order_id is not None:
            order = await self.orders.get(probe.order_id, for_update=True)
        payment = await self.payments.get_by_payload(data.invoice_payload, for_update=True)

        # Re-check under locks (another worker may have booked it meanwhile).
        if await self.payments.get_by_charge_id(data.telegram_payment_charge_id) is not None:
            await self.session.commit()  # nothing changed: release the locks
            return PaymentOutcome(OutcomeKind.DUPLICATE, amount=data.total_amount)

        problem: str | None = None
        if payment is None:
            problem = "unknown_payload"
        elif payment.user_id != user_id:
            problem = "user_mismatch"
        elif data.currency != STARS_CURRENCY or data.currency != payment.currency:
            problem = "currency_mismatch"
        elif data.total_amount != payment.amount:
            problem = "amount_mismatch"
        elif payment.status is not PaymentStatus.PENDING and payment.status is not PaymentStatus.CANCELLED:
            problem = "payment_not_pending"
        elif payment.purpose is PaymentPurpose.ORDER and (
            order is None
            or order.status not in OPEN_ORDER_STATUSES
            or order.total_amount != data.total_amount
        ):
            problem = "order_not_payable"

        if problem is not None:
            return await self._handle_unmatched(user, payment, data, problem)

        assert payment is not None
        now = utcnow()
        payment.status = PaymentStatus.SUCCEEDED
        payment.telegram_payment_charge_id = data.telegram_payment_charge_id
        payment.provider_payment_charge_id = data.provider_payment_charge_id
        payment.paid_at = now

        if payment.purpose is PaymentPurpose.WALLET_TOPUP:
            self.wallet.credit(
                user,
                payment.amount,
                type=TransactionType.TOPUP,
                description="Wallet top-up (Telegram Stars)",
                payment_id=payment.id,
                actor_type=ActorType.USER,
                actor_id=user_id,
            )
            await self.session.commit()
            log.info("payment.topup", payment=payment.public_id, amount=payment.amount)
            return PaymentOutcome(OutcomeKind.TOPUP_CREDITED, payment=payment, amount=payment.amount)

        assert order is not None
        self.wallet.record_external(
            user,
            payment.amount,
            type=TransactionType.STARS_PAYMENT,
            description=f"Order {order.public_id} paid with Telegram Stars",
            payment_id=payment.id,
            order_id=order.id,
            actor_type=ActorType.USER,
            actor_id=user_id,
        )
        await self._mark_order_paid(order, user, PaymentMethod.TELEGRAM_STARS, payment)
        await self.session.commit()
        log.info(
            "payment.order_paid", order=order.public_id, payment=payment.public_id, amount=payment.amount
        )
        return PaymentOutcome(OutcomeKind.ORDER_PAID, payment=payment, order=order, amount=payment.amount)

    async def _handle_unmatched(
        self, user: User, payment: Payment | None, data: SuccessfulPaymentData, reason: str
    ) -> PaymentOutcome:
        """We received Stars we must not keep: store the charge, then refund it (or credit the wallet)."""
        log.warning("payment.unmatched", reason=reason, payload=data.invoice_payload, user_id=user.user_id)
        if payment is None or payment.status is PaymentStatus.SUCCEEDED or payment.user_id != user.user_id:
            # Keep the original record intact; book the stray charge separately.
            payment = Payment(
                public_id=new_payment_public_id(),
                user_id=user.user_id,
                order_id=None,
                purpose=PaymentPurpose.ORDER,
                method=PaymentMethod.TELEGRAM_STARS,
                amount=max(1, data.total_amount),
                currency=data.currency[:8],
            )
            self.session.add(payment)
        payment.status = PaymentStatus.SUCCEEDED
        payment.amount = max(1, data.total_amount)
        payment.telegram_payment_charge_id = data.telegram_payment_charge_id
        payment.provider_payment_charge_id = data.provider_payment_charge_id
        payment.paid_at = utcnow()
        await self.session.flush()
        self.wallet.record_external(
            user,
            payment.amount,
            type=TransactionType.STARS_PAYMENT,
            description=f"Unmatched Stars payment ({reason})",
            payment_id=payment.id,
            actor_type=ActorType.USER,
            actor_id=user.user_id,
        )
        AuditService(self.session).record(
            "payment.unmatched",
            actor_id=None,
            actor_type=ActorType.SYSTEM,
            entity_type="payment",
            entity_id=payment.public_id,
            details={"reason": reason, "amount": data.total_amount},
        )
        await self.session.commit()

        try:
            await self.gateway.refund(
                user_id=user.user_id, telegram_payment_charge_id=data.telegram_payment_charge_id
            )
        except Exception as exc:  # refund failed: never keep the user's money — credit the wallet
            log.error("payment.auto_refund_failed", error=str(exc), payment=payment.public_id)
            locked = await self.users.get_for_update(user.user_id)
            assert locked is not None
            self.wallet.credit(
                locked,
                payment.amount,
                type=TransactionType.ADJUSTMENT,
                description=f"Credit for unmatched payment {payment.public_id}",
                payment_id=payment.id,
            )
            await self.session.commit()
            return PaymentOutcome(
                OutcomeKind.CREDITED_TO_WALLET, payment=payment, amount=payment.amount, reason=reason
            )

        payment.status = PaymentStatus.REFUNDED
        payment.refunded_at = utcnow()
        self.wallet.record_external(
            user,
            payment.amount,
            type=TransactionType.REFUND,
            description=f"Automatic refund ({reason})",
            payment_id=payment.id,
        )
        await self.session.commit()
        return PaymentOutcome(
            OutcomeKind.AUTO_REFUNDED, payment=payment, amount=payment.amount, reason=reason
        )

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
