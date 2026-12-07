from __future__ import annotations

from datetime import timedelta

import pytest

from app.database.models import OrderStatus, utcnow
from app.services.container import Services
from app.services.errors import (
    OrderStateError,
    ProductUnavailableError,
    SalesDisabledError,
    TooManyOpenOrdersError,
)
from app.services.order_state import can_transition, ensure_transition
from tests.conftest import ADMIN_ID, make_product, register

S = OrderStatus


def test_state_machine() -> None:
    assert can_transition(S.PENDING, S.WAITING_FOR_PAYMENT)
    assert can_transition(S.WAITING_FOR_PAYMENT, S.PAID)
    assert can_transition(S.PAID, S.PROCESSING)
    assert can_transition(S.PROCESSING, S.DELIVERED)
    assert can_transition(S.DELIVERED, S.REFUNDED)
    for current, target in [
        (S.PENDING, S.DELIVERED),  # cannot deliver unpaid orders
        (S.WAITING_FOR_PAYMENT, S.PROCESSING),
        (S.CANCELLED, S.PAID),
        (S.REFUNDED, S.PAID),
        (S.DELIVERED, S.PENDING),
    ]:
        assert not can_transition(current, target)
        with pytest.raises(OrderStateError):
            ensure_transition(current, target)


async def test_create_order_snapshots_variant(services: Services) -> None:
    await register(services, 1)
    product, variant = await make_product(services, price=150)
    order = await services.orders.create_order(1, variant.id)
    assert order.status is S.PENDING
    assert order.public_id.startswith("PRM-")
    assert order.total_amount == 150 and order.subtotal_amount == 150
    item = order.item
    assert (item.product_name, item.variant_name, item.unit_price) == (product.name, "100 Stars", 150)
    assert order.expires_at is not None and order.expires_at > utcnow()

    # Price change later does not change the existing order (snapshot).
    await services.products.update_variant_price(variant.id, 999, actor_id=ADMIN_ID)
    refreshed = await services.orders.get_user_order(order.public_id, 1)
    assert refreshed.total_amount == 150


async def test_double_tap_reuses_open_order(services: Services) -> None:
    await register(services, 1)
    _, variant = await make_product(services)
    first = await services.orders.create_order(1, variant.id)
    second = await services.orders.create_order(1, variant.id)
    assert first.id == second.id


async def test_open_order_limit_and_sales_switch(services: Services, ctx) -> None:  # type: ignore[no-untyped-def]
    await register(services, 1)
    services.orders.max_open_orders = 2
    variants = [(await make_product(services))[1] for _ in range(3)]
    await services.orders.create_order(1, variants[0].id)
    await services.orders.create_order(1, variants[1].id)
    with pytest.raises(TooManyOpenOrdersError):
        await services.orders.create_order(1, variants[2].id)
    with pytest.raises(SalesDisabledError):
        await services.orders.create_order(1, variants[2].id, sales_enabled=False)


async def test_unavailable_products_cannot_be_ordered(services: Services) -> None:
    await register(services, 1)
    _, variant = await make_product(services, stock=0)
    with pytest.raises(ProductUnavailableError):
        await services.orders.create_order(1, variant.id)
    _, variant2 = await make_product(services)
    await services.products.toggle_variant(variant2.id, actor_id=ADMIN_ID)
    with pytest.raises(ProductUnavailableError):
        await services.orders.create_order(1, variant2.id)


async def test_cancel_and_expire(services: Services) -> None:
    await register(services, 1)
    _, v1 = await make_product(services)
    _, v2 = await make_product(services)
    order = await services.orders.create_order(1, v1.id)
    cancelled = await services.orders.cancel_order(order.public_id, 1)
    assert cancelled.status is S.CANCELLED and cancelled.cancelled_at is not None
    with pytest.raises(OrderStateError):
        await services.orders.cancel_order(order.public_id, 1)

    stale = await services.orders.create_order(1, v2.id)
    stale.expires_at = utcnow() - timedelta(minutes=1)
    await services.session.commit()
    expired = await services.orders.expire_stale_orders()
    assert [o.public_id for o in expired] == [stale.public_id]
    assert (await services.orders.get_by_public_id(stale.public_id)).status is S.CANCELLED


async def test_user_cannot_see_foreign_orders(services: Services) -> None:
    from app.services.errors import NotFoundError

    await register(services, 1)
    await register(services, 2, username="bob")
    _, variant = await make_product(services)
    order = await services.orders.create_order(1, variant.id)
    with pytest.raises(NotFoundError):
        await services.orders.get_user_order(order.public_id, 2)
    with pytest.raises(NotFoundError):
        await services.orders.cancel_order(order.public_id, 2)
