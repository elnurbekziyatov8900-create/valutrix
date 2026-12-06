from __future__ import annotations

from datetime import UTC, datetime

import pytest
from aiogram.types import Chat, Message
from aiogram.types import User as TgUser

from app.config import Settings
from app.database.models import OrderStatus, TicketStatus
from app.filters import AdminFilter
from app.fulfillment import FulfillmentStatus
from app.services.container import Services
from app.services.errors import OrderStateError
from app.services.support_service import MAX_OPEN_TICKETS
from tests.conftest import ADMIN_ID, make_product, register


def _msg(user_id: int) -> Message:
    return Message(
        message_id=1,
        date=datetime.now(UTC),
        chat=Chat(id=user_id, type="private"),
        from_user=TgUser(id=user_id, is_bot=False, first_name="X"),
        text="/admin",
    )


async def test_admin_filter(settings: Settings) -> None:
    flt = AdminFilter()
    assert await flt(_msg(ADMIN_ID), settings=settings) is True
    assert await flt(_msg(42), settings=settings) is False
    assert await flt(_msg(ADMIN_ID), settings=None) is False


async def test_support_ticket_lifecycle(services: Services) -> None:
    await register(services, 1)
    _, variant = await make_product(services)
    order = await services.orders.create_order(1, variant.id)
    ticket = await services.support.open_ticket(
        user_id=1, order_public_id=order.public_id, text="Where is my order?\nThanks"
    )
    assert ticket.status is TicketStatus.OPEN and ticket.order_id == order.id
    assert ticket.subject == "Where is my order?"

    ticket = await services.support.add_admin_reply(ticket.id, ADMIN_ID, "Processing now")
    assert ticket.status is TicketStatus.IN_PROGRESS
    await services.support.set_status(ticket.id, TicketStatus.RESOLVED, actor_id=ADMIN_ID)
    ticket = await services.support.add_user_message(ticket.id, 1, "Still nothing", None, None)
    assert ticket.status is TicketStatus.OPEN  # a customer reply reopens the ticket
    messages = await services.support.recent_messages(ticket.id)
    assert [m.text for m in messages][-1] == "Still nothing"
    assert len(messages) == 3


async def test_support_rejects_foreign_order_and_limits_tickets(services: Services) -> None:
    from app.services.errors import NotFoundError

    await register(services, 1)
    await register(services, 2, username="bob")
    _, variant = await make_product(services)
    foreign = await services.orders.create_order(2, variant.id)
    with pytest.raises(NotFoundError):
        await services.support.open_ticket(user_id=1, order_public_id=foreign.public_id, text="hi")

    ids = {
        (await services.support.open_ticket(user_id=1, order_public_id=None, text=f"t{i}")).id
        for i in range(MAX_OPEN_TICKETS + 2)
    }
    assert len(ids) == MAX_OPEN_TICKETS


async def test_manual_fulfillment_never_fakes_delivery(services: Services) -> None:
    await register(services, 1)
    topup = await services.payments.create_topup_invoice(1, 250)
    from app.services.payment_service import SuccessfulPaymentData

    await services.payments.process_successful_payment(
        1, SuccessfulPaymentData("XTR", 250, topup.payment_public_id, "c1")
    )
    _, variant = await make_product(services, price=100)
    order = await services.orders.create_order(1, variant.id)
    await services.payments.pay_with_wallet(order.public_id, 1)

    outcome = await services.fulfillment.fulfill(order.id, auto_enabled=True)
    assert outcome is not None and outcome.result.status is FulfillmentStatus.MANUAL
    order = await services.orders.get_by_public_id(order.public_id)
    assert order.status is OrderStatus.PROCESSING and order.delivered_at is None

    delivered = await services.fulfillment.mark_delivered(order.public_id, actor_id=ADMIN_ID)
    assert delivered.status is OrderStatus.DELIVERED and delivered.delivered_at is not None
    with pytest.raises(OrderStateError):
        await services.fulfillment.mark_failed(order.public_id, "late", actor_id=ADMIN_ID)


async def test_cannot_deliver_unpaid_order(services: Services) -> None:
    await register(services, 1)
    _, variant = await make_product(services)
    order = await services.orders.create_order(1, variant.id)
    with pytest.raises(OrderStateError):
        await services.fulfillment.mark_delivered(order.public_id, actor_id=ADMIN_ID)


async def test_block_user_and_settings(services: Services) -> None:
    await register(services, 1)
    user = await services.users.set_blocked(1, True, actor_id=ADMIN_ID)
    assert user.is_blocked
    assert await services.config.get("maintenance_mode") is False
    await services.config.toggle("maintenance_mode", actor_id=ADMIN_ID)
    assert await services.config.get("maintenance_mode") is True
