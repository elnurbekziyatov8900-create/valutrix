"""Automatic Premium delivery: funding the bot's Stars balance, low-balance alerts, waiting orders."""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import Dispatcher
from aiogram.methods import AnswerPreCheckoutQuery, GiftPremiumSubscription, SendInvoice
from aiogram.types import Chat, Message, PreCheckoutQuery, SuccessfulPayment, Update
from aiogram.types import User as TgUser
from sqlalchemy import select

from app.database.models import AuditLog, DeliveryMethod, Order, OrderStatus
from app.fulfillment.telegram import TelegramPremiumGiftProvider
from app.services.bot_stars_service import BotStarsService, BotStarsWatch, fund_payload
from app.services.container import AppContext, Services
from tests.conftest import ADMIN_ID, RecordingSession, make_product, register

BUYER = 1001


async def _premium_order(services: Services, ctx: AppContext, months: int = 3) -> Order:
    """A paid 3-month Premium order for the buyer themself, with automatic delivery on."""
    ctx.registry.register(TelegramPremiumGiftProvider(ctx.bot))
    await services.config.set("auto_fulfillment", True, actor_id=None)
    await register(services, BUYER)
    await services.wallet.adjust(BUYER, 500_000, reason="test funds", actor_id=ADMIN_ID)
    _, variant = await make_product(
        services,
        category="premium",
        price=239_000,
        delivery=DeliveryMethod.TELEGRAM_PREMIUM_GIFT,
        fulfillment_data={"month_count": months},
    )
    order = await services.purchase.buy(
        BUYER, variant.id, recipient_username=None, promo_code=None, idempotency_key="premium-1"
    )
    assert order.status is OrderStatus.PAID
    return order


async def _deliver_with_balance(  # type: ignore[no-untyped-def]
    services: Services, order: Order, balance: int, bot_session: RecordingSession
):
    bot_session.star_balance = balance
    user = await services.users.get(BUYER)
    return await services.checkout.run_fulfillment(order, user, auto_enabled=True)


async def _status(services: Services, order_id: int) -> OrderStatus:
    stmt = select(Order.status).where(Order.id == order_id).execution_options(populate_existing=True)
    return (await services.session.execute(stmt)).scalar_one()


def _gifts(bot_session: RecordingSession) -> list[GiftPremiumSubscription]:
    return [m for m in bot_session.requests if isinstance(m, GiftPremiumSubscription)]


# --- funding invoice ------------------------------------------------------------------------------
async def test_fund_invoice_is_a_stars_invoice_to_the_admin(
    services: Services, ctx: AppContext, bot_session: RecordingSession
) -> None:
    await BotStarsService(services.session, ctx).send_fund_invoice(ADMIN_ID, 2500)
    invoices = [m for m in bot_session.requests if isinstance(m, SendInvoice)]
    assert len(invoices) == 1
    invoice = invoices[0]
    assert invoice.chat_id == ADMIN_ID
    assert invoice.currency == "XTR"
    assert sum(p.amount for p in invoice.prices) == 2500
    assert invoice.payload == fund_payload(ADMIN_ID)


def _pre_checkout(user_id: int, payload: str, amount: int = 2500, currency: str = "XTR") -> Update:
    user = TgUser(id=user_id, is_bot=False, first_name="Boss", language_code="en")
    return Update(
        update_id=50,
        pre_checkout_query=PreCheckoutQuery(
            id="pcq-1", from_user=user, currency=currency, total_amount=amount, invoice_payload=payload
        ),
    )


async def _answers(dp: Dispatcher, ctx: AppContext, bot_session: RecordingSession, update: Update) -> bool:
    bot_session.requests.clear()
    await dp.feed_update(ctx.bot, update)
    answers = [m for m in bot_session.requests if isinstance(m, AnswerPreCheckoutQuery)]
    assert len(answers) == 1, "every pre-checkout query must be answered"
    return bool(answers[0].ok)


async def test_pre_checkout_accepts_only_an_admin_funding_the_bot(
    ctx: AppContext, bot_session: RecordingSession, dispatcher: Dispatcher
) -> None:
    assert await _answers(dispatcher, ctx, bot_session, _pre_checkout(ADMIN_ID, fund_payload(ADMIN_ID)))
    assert not await _answers(dispatcher, ctx, bot_session, _pre_checkout(4242, fund_payload(4242)))
    assert not await _answers(dispatcher, ctx, bot_session, _pre_checkout(ADMIN_ID, "order:PRM-1"))
    assert not await _answers(
        dispatcher, ctx, bot_session, _pre_checkout(ADMIN_ID, fund_payload(ADMIN_ID), currency="USD")
    )


def _paid(user_id: int, amount: int, charge: str = "charge-1") -> Update:
    user = TgUser(id=user_id, is_bot=False, first_name="Boss", language_code="en")
    return Update(
        update_id=51,
        message=Message(
            message_id=51,
            date=datetime.now(UTC),
            chat=Chat(id=user_id, type="private"),
            from_user=user,
            successful_payment=SuccessfulPayment(
                currency="XTR",
                total_amount=amount,
                invoice_payload=fund_payload(user_id),
                telegram_payment_charge_id=charge,
                provider_payment_charge_id="",
            ),
        ),
    )


# --- waiting orders ---------------------------------------------------------------------------------
async def test_low_balance_order_waits_and_is_delivered_after_funding(
    services: Services, ctx: AppContext, bot_session: RecordingSession, dispatcher: Dispatcher
) -> None:
    order = await _premium_order(services, ctx)
    await _deliver_with_balance(services, order, 0, bot_session)
    assert await _status(services, order.id) is OrderStatus.FAILED
    assert _gifts(bot_session) == []
    assert [o.id for o in await BotStarsService(services.session, ctx).waiting_orders()] == [order.id]

    bot_session.star_balance = 3500  # the admin's payment reached the bot's balance
    await dispatcher.feed_update(ctx.bot, _paid(ADMIN_ID, 3500))

    assert await _status(services, order.id) is OrderStatus.DELIVERED
    gifts = _gifts(bot_session)
    assert len(gifts) == 1 and gifts[0].user_id == BUYER and gifts[0].month_count == 3
    assert gifts[0].star_count == 1000
    stmt = select(AuditLog).where(AuditLog.action == "bot_stars.fund")
    entry = (await services.session.execute(stmt)).scalars().one()
    assert entry.actor_id == ADMIN_ID and entry.details["amount"] == 3500
    assert entry.details["charge_id"] == "charge-1"
    assert any("3500" in t.replace(" ", "") for t in bot_session.sent_texts())


async def test_retry_stops_while_the_balance_is_still_short(
    services: Services, ctx: AppContext, bot_session: RecordingSession
) -> None:
    order = await _premium_order(services, ctx, months=12)
    await _deliver_with_balance(services, order, 0, bot_session)
    bot_session.star_balance = 1000  # not enough for 12 months (2500)
    bot_session.requests.clear()
    delivered = await BotStarsService(services.session, ctx).retry_waiting()
    assert delivered == 0
    assert _gifts(bot_session) == []
    assert bot_session.sent_texts() == [], "a retry that cannot succeed must not message anyone"
    assert await _status(services, order.id) is OrderStatus.FAILED


async def test_other_failures_are_not_retried_automatically(
    services: Services, ctx: AppContext, bot_session: RecordingSession
) -> None:
    order = await _premium_order(services, ctx)
    await services.fulfillment.mark_failed(order.public_id, "recipient blocked gifts", actor_id=ADMIN_ID)
    assert await BotStarsService(services.session, ctx).waiting_orders() == []


# --- watch ----------------------------------------------------------------------------------------------
async def test_watch_alerts_admins_once_per_low_balance_spell(
    services: Services, ctx: AppContext, bot_session: RecordingSession
) -> None:
    await services.config.set("auto_fulfillment", True, actor_id=None)
    watch = BotStarsWatch()

    def alerts() -> int:
        return sum("low" in t.lower() and "stars" in t.lower() for t in bot_session.sent_texts())

    bot_session.star_balance = 400
    await watch.check(ctx)
    await watch.check(ctx)
    assert alerts() == 1
    bot_session.star_balance = 9000
    await watch.check(ctx)
    bot_session.star_balance = 100
    await watch.check(ctx)
    assert alerts() == 2


async def test_watch_is_silent_when_automatic_delivery_is_off(
    services: Services, ctx: AppContext, bot_session: RecordingSession
) -> None:
    await services.config.set("auto_fulfillment", False, actor_id=None)
    bot_session.star_balance = 0
    await BotStarsWatch().check(ctx)
    assert bot_session.sent_texts() == []


async def test_watch_delivers_waiting_orders_once_the_balance_allows(
    services: Services, ctx: AppContext, bot_session: RecordingSession
) -> None:
    order = await _premium_order(services, ctx)
    await _deliver_with_balance(services, order, 0, bot_session)
    bot_session.star_balance = 5000  # e.g. Stars moved to the bot some other way
    await BotStarsWatch().check(ctx)
    assert await _status(services, order.id) is OrderStatus.DELIVERED
    assert len(_gifts(bot_session)) == 1


# --- admin panel ----------------------------------------------------------------------------------------
def _admin_callback(data: str, user_id: int = ADMIN_ID) -> Update:
    from aiogram.types import CallbackQuery

    user = TgUser(id=user_id, is_bot=False, first_name="Boss", language_code="en")
    msg = Message(message_id=60, date=datetime.now(UTC), chat=Chat(id=user_id, type="private"), text="⚙️")
    return Update(
        update_id=60,
        callback_query=CallbackQuery(id="cq-1", from_user=user, chat_instance="ci", message=msg, data=data),
    )


async def test_admin_funds_the_bot_from_settings(
    ctx: AppContext, bot_session: RecordingSession, dispatcher: Dispatcher
) -> None:
    from app.keyboards.admin import cb

    bot_session.star_balance = 4000
    await dispatcher.feed_update(ctx.bot, _admin_callback(cb("settings", "stars")))
    texts = [m.text for m in bot_session.requests if hasattr(m, "text") and isinstance(m.text, str)]
    assert any("4 000 ⭐" in t and "Premium" in t for t in texts)  # balance and what it covers

    bot_session.requests.clear()
    await dispatcher.feed_update(ctx.bot, _admin_callback(cb("settings", "stars_pay", id=2500)))
    invoices = [m for m in bot_session.requests if isinstance(m, SendInvoice)]
    assert len(invoices) == 1 and invoices[0].prices[0].amount == 2500


async def test_fund_amount_outside_the_presets_is_refused(
    ctx: AppContext, bot_session: RecordingSession, dispatcher: Dispatcher
) -> None:
    from app.keyboards.admin import cb

    await dispatcher.feed_update(ctx.bot, _admin_callback(cb("settings", "stars_pay", id=999_999)))
    assert not [m for m in bot_session.requests if isinstance(m, SendInvoice)]
