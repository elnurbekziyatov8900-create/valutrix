"""Wallet purchases from the Mini App: quotes, gifting, idempotency, concurrency."""

from __future__ import annotations

import asyncio

import pytest
from sqlalchemy import func, select

from app.database.models import (
    DeliveryMethod,
    DiscountType,
    Order,
    OrderStatus,
    Transaction,
    TransactionType,
)
from app.services.container import AppContext, Services
from app.services.errors import InsufficientBalanceError, OrderStateError, ValidationError
from tests.conftest import ApiClient, make_product, register


async def _fund(services: Services, user_id: int, amount: int) -> None:
    user = await services.users.repo.get(user_id)
    assert user is not None
    services.wallet.credit(user, amount, type=TransactionType.ADJUSTMENT, description="test")
    await services.session.commit()


async def _purchases(services: Services, user_id: int) -> int:
    stmt = select(func.count()).where(
        Transaction.user_id == user_id, Transaction.type == TransactionType.PURCHASE
    )
    return int((await services.session.execute(stmt)).scalar_one())


async def test_quote_with_percent_promo(services: Services) -> None:
    await register(services)
    _, variant = await make_product(services, price=10_250)
    await services.discounts.create(
        code="SALE2", discount_type=DiscountType.PERCENT, value=2, max_uses=None, actor_id=1
    )
    quote = await services.purchase.quote(1001, variant.id, "sale2")
    assert (quote.subtotal, quote.discount, quote.total) == (10_250, 205, 10_045)
    assert quote.promo_ok is True


async def test_quote_bad_promo_does_not_raise(services: Services) -> None:
    await register(services)
    _, variant = await make_product(services, price=10_250)
    quote = await services.purchase.quote(1001, variant.id, "NOPE")
    assert quote.promo_ok is False
    assert quote.promo_error == "error.discount_invalid"
    assert quote.total == 10_250


async def test_purchase_debits_wallet_and_marks_paid(services: Services) -> None:
    await register(services)
    _, variant = await make_product(services, price=10_250)
    await _fund(services, 1001, 20_000)
    order = await services.purchase.buy(
        1001, variant.id, recipient_username=None, promo_code=None, idempotency_key="key-00000001"
    )
    assert order.status is OrderStatus.PAID
    assert order.recipient_user_id == 1001
    user = await services.users.repo.get(1001)
    assert user is not None and user.balance == 9_750
    tx = (
        await services.session.execute(
            select(Transaction).where(Transaction.type == TransactionType.PURCHASE)
        )
    ).scalar_one()
    assert tx.wallet_delta == -10_250


async def test_purchase_insufficient_raises_and_keeps_money(services: Services) -> None:
    await register(services)
    _, variant = await make_product(services, price=10_250)
    await _fund(services, 1001, 1_000)
    try:
        await services.purchase.buy(
            1001, variant.id, recipient_username=None, promo_code=None, idempotency_key="key-00000001"
        )
    except InsufficientBalanceError:
        pass
    else:
        raise AssertionError("expected InsufficientBalanceError")
    await services.session.rollback()
    user = await services.users.repo.get(1001)
    assert user is not None and user.balance == 1_000


async def test_purchase_insufficient_returns_402(api: ApiClient, services: Services) -> None:
    await register(services)
    _, variant = await make_product(services, price=10_250)
    await _fund(services, 1001, 1_000)
    r = await api.login(1001).post(
        "/api/app/orders", json={"variant_id": variant.id, "idempotency_key": "key-00000001"}
    )
    assert r.status == 402
    body = await r.json()
    assert body["error"]["code"] == "insufficient_balance"
    assert body["error"]["need"] == 9_250


async def test_purchase_idempotent(services: Services) -> None:
    await register(services)
    _, variant = await make_product(services, price=10_250)
    await _fund(services, 1001, 50_000)
    first = await services.purchase.buy(
        1001, variant.id, recipient_username=None, promo_code=None, idempotency_key="same-key-123"
    )
    second = await services.purchase.buy(
        1001, variant.id, recipient_username=None, promo_code=None, idempotency_key="same-key-123"
    )
    assert first.public_id == second.public_id
    assert await _purchases(services, 1001) == 1


async def test_purchase_rejects_bad_idempotency_key(services: Services) -> None:
    await register(services)
    _, variant = await make_product(services, price=10_250)
    try:
        await services.purchase.buy(
            1001, variant.id, recipient_username=None, promo_code=None, idempotency_key="x"
        )
    except ValidationError:
        return
    raise AssertionError("expected ValidationError")


async def test_purchase_concurrent_last_money(ctx: AppContext, services: Services) -> None:
    await register(services)
    _, variant = await make_product(services, price=10_250)
    await _fund(services, 1001, 10_250)

    async def attempt(key: str) -> str:
        async with ctx.session_factory() as session:
            try:
                order = await Services(session, ctx).purchase.buy(
                    1001, variant.id, recipient_username=None, promo_code=None, idempotency_key=key
                )
            except InsufficientBalanceError:
                return "insufficient"
            return order.status.value

    results = await asyncio.gather(attempt("parallel-key-1"), attempt("parallel-key-2"))
    assert sorted(results) == ["PAID", "insufficient"]
    services.session.expire_all()
    user = await services.users.repo.get(1001)
    assert user is not None and user.balance == 0
    assert await _purchases(services, 1001) == 1


async def test_gift_to_verified_keeps_auto_delivery(services: Services) -> None:
    await register(services)
    await register(services, 2002, username="bob_gift")
    _, variant = await make_product(
        services,
        price=10_250,
        delivery=DeliveryMethod.TELEGRAM_PREMIUM_GIFT,
        fulfillment_data={"month_count": 3},
    )
    await _fund(services, 1001, 20_000)
    order = await services.purchase.buy(
        1001, variant.id, recipient_username="@Bob_Gift", promo_code=None, idempotency_key="gift-key-001"
    )
    assert order.recipient_user_id == 2002
    assert order.recipient_username == "bob_gift"
    assert order.item.delivery_method is DeliveryMethod.TELEGRAM_PREMIUM_GIFT


async def test_gift_to_unverified_is_manual(services: Services) -> None:
    await register(services)
    _, variant = await make_product(
        services,
        price=10_250,
        delivery=DeliveryMethod.TELEGRAM_PREMIUM_GIFT,
        fulfillment_data={"month_count": 3},
    )
    await _fund(services, 1001, 20_000)
    order = await services.purchase.buy(
        1001, variant.id, recipient_username="stranger_x", promo_code=None, idempotency_key="gift-key-002"
    )
    assert order.recipient_user_id is None
    assert order.recipient_username == "stranger_x"
    assert order.item.delivery_method is DeliveryMethod.MANUAL


async def test_gift_invalid_username_400(api: ApiClient, services: Services) -> None:
    await register(services)
    _, variant = await make_product(services, price=10_250)
    await _fund(services, 1001, 20_000)
    r = await api.login(1001).post(
        "/api/app/orders",
        json={"variant_id": variant.id, "recipient_username": "x!", "idempotency_key": "key-00000002"},
    )
    assert r.status == 400
    assert (await r.json())["error"]["code"] == "bad_username"
    user = await services.users.repo.get(1001)
    assert user is not None and user.balance == 20_000


async def test_order_endpoint_with_promo(api: ApiClient, services: Services, ctx: AppContext) -> None:
    await register(services)
    _, variant = await make_product(services, price=10_250)
    await services.discounts.create(
        code="SALE2", discount_type=DiscountType.PERCENT, value=2, max_uses=None, actor_id=1
    )
    await _fund(services, 1001, 20_000)
    api.login(1001)
    r = await api.post("/api/app/quote", json={"variant_id": variant.id, "promo_code": "SALE2"})
    assert (await r.json()) == {
        "subtotal": 10_250,
        "discount": 205,
        "total": 10_045,
        "promo": {"ok": True, "error_code": None, "message": None},
    }
    r = await api.post(
        "/api/app/orders",
        json={"variant_id": variant.id, "promo_code": "SALE2", "idempotency_key": "key-00000003"},
    )
    assert r.status == 200
    body = await r.json()
    assert body["total"] == 10_045
    assert body["discount"] == 205
    assert body["recipient"] is None
    assert body["status"] == "processing"
    await asyncio.gather(*ctx.background_tasks)
    r = await api.get(f"/api/app/orders/{body['id']}")
    assert (await r.json())["status"] == "processing"  # MANUAL delivery waits for the operator


async def test_orders_list_maps_failed_to_processing(api: ApiClient, services: Services) -> None:
    await register(services)
    _, variant = await make_product(services, price=10_250)
    await _fund(services, 1001, 20_000)
    order = await services.purchase.buy(
        1001, variant.id, recipient_username=None, promo_code=None, idempotency_key="key-00000004"
    )
    await services.fulfillment.mark_failed(order.public_id, "no stars", actor_id=1)
    r = await api.login(1001).get("/api/app/orders?group=active")
    body = await r.json()
    assert [o["status"] for o in body["orders"]] == ["processing"]
    assert body["has_more"] is False


async def test_failed_delivery_tells_customer_processing(services: Services, ctx: AppContext) -> None:
    from app.fulfillment import FulfillmentResult, FulfillmentStatus

    class Broken:
        method = DeliveryMethod.TELEGRAM_PREMIUM_GIFT

        async def deliver(self, order, item):  # type: ignore[no-untyped-def]
            return FulfillmentResult(FulfillmentStatus.FAILED, "bot has no stars")

    ctx.registry.register(Broken())
    user = await register(services)
    _, variant = await make_product(
        services,
        price=10_250,
        delivery=DeliveryMethod.TELEGRAM_PREMIUM_GIFT,
        fulfillment_data={"month_count": 3},
    )
    await _fund(services, 1001, 20_000)
    order = await services.purchase.buy(
        1001, variant.id, recipient_username=None, promo_code=None, idempotency_key="key-00000005"
    )
    await services.checkout.after_order_paid(order, user, auto_enabled=True)
    texts = ctx.bot.session.sent_texts()  # type: ignore[attr-defined]
    to_customer = [t for t in texts if "Order in progress" in t or "taking longer" in t]
    assert any("Order in progress" in t for t in to_customer)
    assert not any("taking longer" in t for t in to_customer)


async def test_purchase_same_key_in_parallel_returns_the_paid_order(
    ctx: AppContext, services: Services
) -> None:
    """Review: a double tap that reaches the server twice at once must not show an error to either tap."""
    await register(services)
    _, variant = await make_product(services, price=10_250)
    await _fund(services, 1001, 50_000)

    async def attempt() -> tuple[str, str]:
        async with ctx.session_factory() as session:
            order = await Services(session, ctx).purchase.buy(
                1001, variant.id, recipient_username=None, promo_code=None, idempotency_key="dup-key-0001"
            )
            return order.public_id, order.status.value

    results = await asyncio.gather(*(attempt() for _ in range(3)), return_exceptions=True)
    assert all(isinstance(r, tuple) for r in results), results
    assert len({r[0] for r in results if isinstance(r, tuple)}) == 1
    assert all(r[1] == "PAID" for r in results if isinstance(r, tuple))
    assert await _purchases(services, 1001) == 1


async def test_failed_checkout_is_cancelled_and_its_key_cannot_pay_another_recipient(
    services: Services,
) -> None:
    """Review: a key that failed for a gift must never later pay that gift when the buyer chose "for me"."""
    await register(services)
    _, variant = await make_product(services, price=10_250)
    with pytest.raises(InsufficientBalanceError):
        await services.purchase.buy(
            1001,
            variant.id,
            recipient_username="@someone_else",
            promo_code=None,
            idempotency_key="key-reuse-01",
        )
    status = await services.session.scalar(
        select(Order.status).where(Order.idempotency_key == "app:1001:key-reuse-01")
    )
    assert status is OrderStatus.CANCELLED  # no stale PENDING order

    await _fund(services, 1001, 50_000)
    with pytest.raises(OrderStateError):
        await services.purchase.buy(
            1001, variant.id, recipient_username=None, promo_code=None, idempotency_key="key-reuse-01"
        )
    assert await _purchases(services, 1001) == 0

    order = await services.purchase.buy(
        1001, variant.id, recipient_username=None, promo_code=None, idempotency_key="key-fresh-02"
    )
    assert order.status is OrderStatus.PAID and order.recipient_user_id == 1001


async def test_open_order_with_same_key_but_other_request_is_refused(services: Services) -> None:
    """A key that is still in flight for one request cannot be reused for a different one."""
    await register(services)
    _, variant = await make_product(services, price=10_250)
    _, other = await make_product(services, price=5_000)
    await _fund(services, 1001, 50_000)
    pending = await services.orders.create_order(1001, variant.id, idempotency_key="app:1001:inflight-0001")
    await services.orders.set_recipient(pending.public_id, 1001, "someone_else")

    for kwargs in (
        {"variant_id": variant.id, "recipient_username": None},  # same item, other recipient
        {"variant_id": other.id, "recipient_username": "@someone_else"},  # other item
    ):
        with pytest.raises(OrderStateError):
            await services.purchase.buy(
                1001,
                kwargs["variant_id"],
                recipient_username=kwargs["recipient_username"],  # type: ignore[arg-type]
                promo_code=None,
                idempotency_key="inflight-0001",
            )
    assert await _purchases(services, 1001) == 0
