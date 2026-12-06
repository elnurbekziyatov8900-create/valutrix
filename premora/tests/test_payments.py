from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.database.models import (
    DiscountType,
    OrderStatus,
    Payment,
    PaymentStatus,
    ReferralEvent,
    ReferralEventType,
    Transaction,
    TransactionType,
)
from app.services.container import Services
from app.services.errors import InsufficientBalanceError, OrderStateError, RefundError
from app.services.payment_service import OutcomeKind, SuccessfulPaymentData
from tests.conftest import ADMIN_ID, FakeGateway, make_product, register


async def _order_with_invoice(services: Services, user_id: int = 1, price: int = 120):  # type: ignore[no-untyped-def]
    _, variant = await make_product(services, price=price)
    order = await services.orders.create_order(user_id, variant.id)
    invoice = await services.payments.create_order_invoice(order.public_id, user_id)
    return order, invoice


def _paid(
    payload: str, amount: int, charge: str = "charge-1", currency: str = "XTR"
) -> SuccessfulPaymentData:
    return SuccessfulPaymentData(
        currency=currency, total_amount=amount, invoice_payload=payload, telegram_payment_charge_id=charge
    )


async def test_invoice_moves_order_to_waiting(services: Services, gateway: FakeGateway) -> None:
    await register(services, 1)
    order, invoice = await _order_with_invoice(services)
    assert order.status is OrderStatus.WAITING_FOR_PAYMENT
    assert gateway.invoices[-1]["payload"] == invoice.payment_public_id
    assert gateway.invoices[-1]["amount"] == 120
    # Requesting the invoice again reuses the same pending payment.
    again = await services.payments.create_order_invoice(order.public_id, 1)
    assert again.payment_public_id == invoice.payment_public_id


async def test_pre_checkout_validation(services: Services) -> None:
    await register(services, 1)
    order, invoice = await _order_with_invoice(services)
    check = services.payments.validate_pre_checkout
    assert await check(user_id=1, payload=invoice.payment_public_id, currency="XTR", total_amount=120) is None
    assert (
        await check(user_id=1, payload=invoice.payment_public_id, currency="XTR", total_amount=1)
        == "error.payment_mismatch"
    )
    assert (
        await check(user_id=1, payload=invoice.payment_public_id, currency="USD", total_amount=120)
        == "error.payment_mismatch"
    )
    assert (
        await check(user_id=2, payload=invoice.payment_public_id, currency="XTR", total_amount=120)
        == "error.payment_unknown"
    )
    assert (
        await check(user_id=1, payload="PAYnope", currency="XTR", total_amount=120) == "error.payment_unknown"
    )
    await services.orders.cancel_order(order.public_id, 1)
    assert (
        await check(user_id=1, payload=invoice.payment_public_id, currency="XTR", total_amount=120)
        is not None
    )


async def test_successful_payment_marks_order_paid(services: Services) -> None:
    source = await services.referrals.create_source("ielts", "IELTS", None, actor_id=ADMIN_ID)
    user = await register(services, 1)
    await services.referrals.attribute(user, is_new=True, payload="source_ielts")
    await services.session.commit()

    _, invoice = await _order_with_invoice(services)
    outcome = await services.payments.process_successful_payment(1, _paid(invoice.payment_public_id, 120))
    assert outcome.kind is OutcomeKind.ORDER_PAID
    assert outcome.order is not None and outcome.order.status is OrderStatus.PAID
    assert outcome.order.paid_at is not None

    user = await services.users.get(1)
    assert (user.total_orders, user.total_spent, user.balance) == (1, 120, 0)
    payment = outcome.payment
    assert payment is not None and payment.status is PaymentStatus.SUCCEEDED
    assert payment.telegram_payment_charge_id == "charge-1"

    tx = (await services.session.execute(select(Transaction))).scalars().all()
    assert [(t.type, t.amount, t.wallet_delta) for t in tx] == [(TransactionType.STARS_PAYMENT, 120, 0)]
    purchase = (
        await services.session.execute(
            select(ReferralEvent).where(ReferralEvent.event_type == ReferralEventType.PURCHASE)
        )
    ).scalar_one()
    assert purchase.source_id == source.id and purchase.amount == 120

    stats = {s.code: s for s in await services.referrals.stats()}
    assert stats["ielts"].users == 1 and stats["ielts"].purchases == 1 and stats["ielts"].revenue == 120
    assert stats["ielts"].conversion_rate == 100.0


async def test_duplicate_successful_payment_is_ignored(services: Services) -> None:
    await register(services, 1)
    _, invoice = await _order_with_invoice(services)
    data = _paid(invoice.payment_public_id, 120)
    assert (await services.payments.process_successful_payment(1, data)).kind is OutcomeKind.ORDER_PAID
    assert (await services.payments.process_successful_payment(1, data)).kind is OutcomeKind.DUPLICATE
    user = await services.users.get(1)
    assert user.total_orders == 1 and user.total_spent == 120
    count = (await services.session.execute(select(func.count(Transaction.id)))).scalar_one()
    assert count == 1


async def test_unmatched_payment_is_refunded(services: Services, gateway: FakeGateway) -> None:
    await register(services, 1)
    outcome = await services.payments.process_successful_payment(1, _paid("PAYunknown", 77, "charge-x"))
    assert outcome.kind is OutcomeKind.AUTO_REFUNDED
    assert gateway.refunds == [{"user_id": 1, "charge_id": "charge-x"}]
    assert outcome.payment is not None and outcome.payment.status is PaymentStatus.REFUNDED
    assert (await services.users.get(1)).balance == 0


async def test_payment_for_cancelled_order_is_refunded(services: Services, gateway: FakeGateway) -> None:
    await register(services, 1)
    order, invoice = await _order_with_invoice(services)
    await services.orders.cancel_order(order.public_id, 1)
    outcome = await services.payments.process_successful_payment(1, _paid(invoice.payment_public_id, 120))
    assert outcome.kind is OutcomeKind.AUTO_REFUNDED and outcome.reason == "order_not_payable"
    assert (await services.orders.get_by_public_id(order.public_id)).status is OrderStatus.CANCELLED
    assert len(gateway.refunds) == 1


async def test_failed_auto_refund_credits_wallet(services: Services, gateway: FakeGateway) -> None:
    await register(services, 1)
    gateway.fail_refund = True
    outcome = await services.payments.process_successful_payment(1, _paid("PAYunknown", 50, "charge-y"))
    assert outcome.kind is OutcomeKind.CREDITED_TO_WALLET
    assert (await services.users.get(1)).balance == 50


async def test_topup_and_wallet_payment(services: Services, gateway: FakeGateway) -> None:
    await register(services, 1)
    topup = await services.payments.create_topup_invoice(1, 250)
    outcome = await services.payments.process_successful_payment(
        1, _paid(topup.payment_public_id, 250, "c-top")
    )
    assert outcome.kind is OutcomeKind.TOPUP_CREDITED
    assert (await services.users.get(1)).balance == 250

    _, variant = await make_product(services, price=200)
    order = await services.orders.create_order(1, variant.id)
    paid = await services.payments.pay_with_wallet(order.public_id, 1)
    assert paid.status is OrderStatus.PAID
    user = await services.users.get(1)
    assert user.balance == 50 and user.total_spent == 200

    history = await services.wallet.history(1)
    assert [t.balance_after for t in history if t.wallet_delta] == [50, 250]

    with pytest.raises(OrderStateError):
        await services.payments.pay_with_wallet(order.public_id, 1)


async def test_topup_amount_must_be_allowed(services: Services) -> None:
    from app.services.errors import ValidationError

    await register(services, 1)
    with pytest.raises(ValidationError):
        await services.payments.create_topup_invoice(1, 7)


async def test_insufficient_balance_changes_nothing(services: Services) -> None:
    await register(services, 1)
    _, variant = await make_product(services, price=500)
    order = await services.orders.create_order(1, variant.id)
    public_id = order.public_id
    with pytest.raises(InsufficientBalanceError):
        await services.payments.pay_with_wallet(public_id, 1)
    await services.session.rollback()  # what DatabaseMiddleware does when a handler raises
    assert (await services.orders.get_by_public_id(public_id)).status is OrderStatus.PENDING
    assert (await services.session.execute(select(func.count(Payment.id)))).scalar_one() == 0


async def test_refund_stars_order(services: Services, gateway: FakeGateway) -> None:
    await register(services, 1)
    order, invoice = await _order_with_invoice(services)
    await services.payments.process_successful_payment(1, _paid(invoice.payment_public_id, 120, "c-ref"))
    refunded = await services.payments.refund_order(order.public_id, actor_id=ADMIN_ID, reason="test")
    assert refunded.status is OrderStatus.REFUNDED and refunded.refunded_at is not None
    assert gateway.refunds[-1]["charge_id"] == "c-ref"
    user = await services.users.get(1)
    assert user.total_orders == 0 and user.total_spent == 0
    with pytest.raises(RefundError):
        await services.payments.refund_order(order.public_id, actor_id=ADMIN_ID)


async def test_refund_wallet_order_returns_balance(services: Services, gateway: FakeGateway) -> None:
    await register(services, 1)
    topup = await services.payments.create_topup_invoice(1, 100)
    await services.payments.process_successful_payment(1, _paid(topup.payment_public_id, 100, "c-w"))
    _, variant = await make_product(services, price=100)
    order = await services.orders.create_order(1, variant.id)
    await services.payments.pay_with_wallet(order.public_id, 1)
    await services.payments.refund_order(order.public_id, actor_id=ADMIN_ID)
    assert (await services.users.get(1)).balance == 100
    assert gateway.refunds == []


async def test_failed_telegram_refund_keeps_order_paid(services: Services, gateway: FakeGateway) -> None:
    await register(services, 1)
    order, invoice = await _order_with_invoice(services)
    await services.payments.process_successful_payment(1, _paid(invoice.payment_public_id, 120))
    gateway.fail_refund = True
    with pytest.raises(RefundError):
        await services.payments.refund_order(order.public_id, actor_id=ADMIN_ID)
    assert (await services.orders.get_by_public_id(order.public_id)).status is OrderStatus.PAID


async def test_refunded_payment_reconcile_is_idempotent(services: Services) -> None:
    await register(services, 1)
    order, invoice = await _order_with_invoice(services)
    await services.payments.process_successful_payment(1, _paid(invoice.payment_public_id, 120, "c-r"))
    first = await services.payments.reconcile_refunded_payment(1, "c-r")
    second = await services.payments.reconcile_refunded_payment(1, "c-r")
    assert first is not None and first.status is PaymentStatus.REFUNDED and second is not None
    assert (await services.orders.get_by_public_id(order.public_id)).status is OrderStatus.REFUNDED
    refunds = (
        await services.session.execute(select(func.count()).where(Transaction.type == TransactionType.REFUND))
    ).scalar_one()
    assert refunds == 1
    assert await services.payments.reconcile_refunded_payment(1, "unknown") is None


async def test_discount_invalidates_old_invoice(services: Services, gateway: FakeGateway) -> None:
    await register(services, 1)
    await services.discounts.create(
        code="SAVE10", discount_type=DiscountType.PERCENT, value=10, max_uses=5, actor_id=ADMIN_ID
    )
    order, invoice = await _order_with_invoice(services, price=200)
    discounted = await services.orders.apply_discount(order.public_id, 1, "save10")
    assert discounted.total_amount == 180 and discounted.discount_amount == 20

    # The old 200-Star invoice can no longer be paid ...
    assert (
        await services.payments.validate_pre_checkout(
            user_id=1, payload=invoice.payment_public_id, currency="XTR", total_amount=200
        )
        is not None
    )
    # ... and if Telegram still charges it, the money is returned automatically.
    stale = await services.payments.process_successful_payment(
        1, _paid(invoice.payment_public_id, 200, "c-old")
    )
    assert stale.kind is OutcomeKind.AUTO_REFUNDED

    fresh = await services.payments.create_order_invoice(order.public_id, 1)
    assert fresh.amount == 180
    outcome = await services.payments.process_successful_payment(
        1, _paid(fresh.payment_public_id, 180, "c-new")
    )
    assert outcome.kind is OutcomeKind.ORDER_PAID
    code = await services.discounts.get_by_code("SAVE10")
    assert code is not None and code.used_count == 1


async def test_stock_decrements_on_payment(services: Services) -> None:
    await register(services, 1)
    _, variant = await make_product(services, price=50, stock=1)
    order = await services.orders.create_order(1, variant.id)
    invoice = await services.payments.create_order_invoice(order.public_id, 1)
    await services.payments.process_successful_payment(1, _paid(invoice.payment_public_id, 50))
    refreshed = await services.products.admin_get_variant(variant.id)
    assert refreshed.stock == 0
