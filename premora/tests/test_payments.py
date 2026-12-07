"""Wallet payments for orders, refunds, and reconciliation of legacy Telegram Stars payments."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.database.models import (
    DiscountType,
    Order,
    OrderStatus,
    Payment,
    PaymentMethod,
    PaymentPurpose,
    PaymentStatus,
    ReferralEvent,
    ReferralEventType,
    Transaction,
    TransactionType,
    utcnow,
)
from app.services.container import Services
from app.services.errors import InsufficientBalanceError, OrderStateError, RefundError
from app.services.order_service import transition
from tests.conftest import ADMIN_ID, FakeGateway, make_product, register


async def _fund(services: Services, user_id: int, amount: int) -> None:
    await services.wallet.adjust(user_id, amount, reason="test funds", actor_id=ADMIN_ID)


async def _buy(
    services: Services, variant_id: int, *, promo: str | None = None, key: str = "checkout-1"
) -> Order:
    return await services.purchase.buy(
        1, variant_id, recipient_username=None, promo_code=promo, idempotency_key=key
    )


async def _legacy_stars_order(services: Services, charge: str, price: int = 120) -> Order:
    """An order that was paid with a Telegram Stars invoice before the switch to so'm."""
    _, variant = await make_product(services, price=price)
    order = await services.orders.create_order(1, variant.id)
    order = await services.orders.orders.get_by_public_id(order.public_id, for_update=True)
    assert order is not None
    services.session.add(
        Payment(
            public_id=f"PAY{charge.upper()}",
            user_id=1,
            order_id=order.id,
            purpose=PaymentPurpose.ORDER,
            method=PaymentMethod.TELEGRAM_STARS,
            status=PaymentStatus.SUCCEEDED,
            amount=price,
            currency="XTR",
            telegram_payment_charge_id=charge,
            paid_at=utcnow(),
        )
    )
    transition(order, OrderStatus.PAID)
    order.payment_method = PaymentMethod.TELEGRAM_STARS
    user = await services.users.get(1)
    user.total_orders += 1
    user.total_spent += price
    await services.session.commit()
    return order


async def test_wallet_purchase_marks_order_paid(services: Services) -> None:
    source = await services.referrals.create_source("ielts", "IELTS", None, actor_id=ADMIN_ID)
    user = await register(services, 1)
    await services.referrals.attribute(user, is_new=True, payload="source_ielts")
    await services.session.commit()
    await _fund(services, 1, 200)

    _, variant = await make_product(services, price=120)
    order = await _buy(services, variant.id)
    assert order.status is OrderStatus.PAID and order.paid_at is not None
    assert order.payment_method is PaymentMethod.WALLET

    user = await services.users.get(1)
    assert (user.total_orders, user.total_spent, user.balance) == (1, 120, 80)
    tx = (
        await services.session.execute(
            select(Transaction).where(Transaction.type == TransactionType.PURCHASE)
        )
    ).scalar_one()
    assert (tx.amount, tx.wallet_delta) == (120, -120)

    purchase = (
        await services.session.execute(
            select(ReferralEvent).where(ReferralEvent.event_type == ReferralEventType.PURCHASE)
        )
    ).scalar_one()
    assert purchase.source_id == source.id and purchase.amount == 120
    stats = {s.code: s for s in await services.referrals.stats()}
    assert stats["ielts"].users == 1 and stats["ielts"].purchases == 1 and stats["ielts"].revenue == 120


async def test_wallet_payment_cannot_be_repeated(services: Services) -> None:
    await register(services, 1)
    await _fund(services, 1, 250)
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


async def test_insufficient_balance_changes_nothing(services: Services) -> None:
    await register(services, 1)
    _, variant = await make_product(services, price=500)
    order = await services.orders.create_order(1, variant.id)
    public_id = order.public_id
    with pytest.raises(InsufficientBalanceError):
        await services.payments.pay_with_wallet(public_id, 1)
    await services.session.rollback()  # what the request handlers do when a service raises
    assert (await services.orders.get_by_public_id(public_id)).status is OrderStatus.PENDING
    assert (await services.session.execute(select(func.count(Payment.id)))).scalar_one() == 0


async def test_refund_legacy_stars_order(services: Services, gateway: FakeGateway) -> None:
    await register(services, 1)
    order = await _legacy_stars_order(services, "c-ref")
    refunded = await services.payments.refund_order(order.public_id, actor_id=ADMIN_ID, reason="test")
    assert refunded.status is OrderStatus.REFUNDED and refunded.refunded_at is not None
    assert gateway.refunds[-1]["charge_id"] == "c-ref"
    user = await services.users.get(1)
    assert (user.total_orders, user.total_spent, user.balance) == (0, 0, 0)
    with pytest.raises(RefundError):
        await services.payments.refund_order(order.public_id, actor_id=ADMIN_ID)


async def test_refund_wallet_order_returns_balance(services: Services, gateway: FakeGateway) -> None:
    await register(services, 1)
    await _fund(services, 1, 100)
    _, variant = await make_product(services, price=100)
    order = await _buy(services, variant.id)
    assert (await services.users.get(1)).balance == 0
    await services.payments.refund_order(order.public_id, actor_id=ADMIN_ID)
    assert (await services.users.get(1)).balance == 100
    assert gateway.refunds == []


async def test_failed_telegram_refund_keeps_order_paid(services: Services, gateway: FakeGateway) -> None:
    await register(services, 1)
    order = await _legacy_stars_order(services, "c-fail")
    gateway.fail_refund = True
    with pytest.raises(RefundError):
        await services.payments.refund_order(order.public_id, actor_id=ADMIN_ID)
    assert (await services.orders.get_by_public_id(order.public_id)).status is OrderStatus.PAID


async def test_refunded_payment_reconcile_is_idempotent(services: Services) -> None:
    await register(services, 1)
    order = await _legacy_stars_order(services, "c-r")
    first = await services.payments.reconcile_refunded_payment(1, "c-r")
    second = await services.payments.reconcile_refunded_payment(1, "c-r")
    assert first is not None and first.status is PaymentStatus.REFUNDED and second is not None
    assert (await services.orders.get_by_public_id(order.public_id)).status is OrderStatus.REFUNDED
    refunds = (
        await services.session.execute(select(func.count()).where(Transaction.type == TransactionType.REFUND))
    ).scalar_one()
    assert refunds == 1
    assert await services.payments.reconcile_refunded_payment(1, "unknown") is None


async def test_promo_code_applies_to_wallet_purchase(services: Services) -> None:
    await register(services, 1)
    await services.discounts.create(
        code="SAVE10", discount_type=DiscountType.PERCENT, value=10, max_uses=5, actor_id=ADMIN_ID
    )
    await _fund(services, 1, 200)
    _, variant = await make_product(services, price=200)
    order = await _buy(services, variant.id, promo="save10")
    assert order.status is OrderStatus.PAID
    assert (order.total_amount, order.discount_amount) == (180, 20)
    assert (await services.users.get(1)).balance == 20
    code = await services.discounts.get_by_code("SAVE10")
    assert code is not None and code.used_count == 1


async def test_stock_decrements_on_payment(services: Services) -> None:
    await register(services, 1)
    await _fund(services, 1, 50)
    _, variant = await make_product(services, price=50, stock=1)
    await _buy(services, variant.id)
    refreshed = await services.products.admin_get_variant(variant.id)
    assert refreshed.stock == 0


async def test_refund_of_legacy_stars_wallet_payment_is_refused(services: Services) -> None:
    """A wallet payment made in Stars before the switch must not come back as the same number of so'm."""
    await register(services, 1)
    _, variant = await make_product(services, price=150)
    order = await services.orders.create_order(1, variant.id)
    order = await services.orders.orders.get_by_public_id(order.public_id, for_update=True)
    assert order is not None
    services.session.add(
        Payment(
            public_id="PAYLEGACYWALLET",
            user_id=1,
            order_id=order.id,
            purpose=PaymentPurpose.ORDER,
            method=PaymentMethod.WALLET,
            status=PaymentStatus.SUCCEEDED,
            amount=150,
            currency="XTR",
            paid_at=utcnow(),
        )
    )
    transition(order, OrderStatus.PAID)
    await services.session.commit()
    public_id = order.public_id
    with pytest.raises(RefundError):
        await services.payments.refund_order(public_id, actor_id=ADMIN_ID)
    await services.session.rollback()
    assert (await services.users.get(1)).balance == 0
    assert (await services.orders.get_by_public_id(public_id)).status is OrderStatus.PAID
