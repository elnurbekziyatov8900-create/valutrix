"""Admin side of wallet top-ups: receipt review buttons, card settings, manual balance adjustment."""

from __future__ import annotations

from datetime import UTC, datetime
from itertools import count

from aiogram import Dispatcher
from aiogram.methods import AnswerCallbackQuery, EditMessageCaption
from aiogram.types import CallbackQuery, Chat, Message, PhotoSize, Update
from aiogram.types import User as TgUser
from sqlalchemy import func, select

from app.database.models import (
    PaymentMethod,
    PaymentStatus,
    Transaction,
    TransactionType,
)
from app.keyboards.callbacks import AdminCB
from app.services.container import AppContext, Services
from tests.conftest import ADMIN_ID, RecordingSession, register

CARDS = [{"label": "Humo", "number": "9860123412341234", "holder": "ALI VALIYEV"}]
_ids = count(100)


def _tg(user_id: int) -> TgUser:
    return TgUser(id=user_id, is_bot=False, first_name="Boss", language_code="en")


def _callback(user_id: int, data: AdminCB, *, photo: bool = True) -> Update:
    msg = Message(
        message_id=next(_ids),
        date=datetime.now(UTC),
        chat=Chat(id=user_id, type="private"),
        from_user=_tg(user_id),
        caption="💳 Top-up" if photo else None,
        text=None if photo else "screen",
        photo=[PhotoSize(file_id="p", file_unique_id="u", width=1, height=1)] if photo else None,
    )
    return Update(
        update_id=next(_ids),
        callback_query=CallbackQuery(
            id=str(next(_ids)), from_user=_tg(user_id), chat_instance="ci", message=msg, data=data.pack()
        ),
    )


def _text(user_id: int, text: str) -> Update:
    return Update(
        update_id=next(_ids),
        message=Message(
            message_id=next(_ids),
            date=datetime.now(UTC),
            chat=Chat(id=user_id, type="private"),
            from_user=_tg(user_id),
            text=text,
        ),
    )


async def _pending_topup(services: Services, amount: int = 50_000):  # type: ignore[no-untyped-def]
    await register(services)
    await services.config.set("topup_cards", CARDS, actor_id=None)
    payment, _ = await services.topups.create(1001, amount, PaymentMethod.CARD_TRANSFER)
    payment.receipt_file_id = "photo-1"
    await services.session.commit()
    return payment


async def _topup_count(services: Services) -> int:
    stmt = select(func.count()).where(Transaction.type == TransactionType.TOPUP)
    return int((await services.session.execute(stmt)).scalar_one())


async def _balance(services: Services, user_id: int = 1001) -> int:
    services.session.expire_all()
    user = await services.users.repo.get(user_id)
    assert user is not None
    return user.balance


async def test_approve_credits_and_edits_caption(
    ctx: AppContext, services: Services, dispatcher: Dispatcher, bot_session: RecordingSession
) -> None:
    payment = await _pending_topup(services)
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="topups", action="ok", id=payment.id))
    )
    assert await _balance(services) == 50_000
    assert any("50 000 so'm" in t for t in bot_session.sent_texts())
    edits = [m for m in bot_session.requests if isinstance(m, EditMessageCaption)]
    assert edits and "Approved" in (edits[-1].caption or "")


async def test_approve_twice_credits_once(
    ctx: AppContext, services: Services, dispatcher: Dispatcher, bot_session: RecordingSession
) -> None:
    payment = await _pending_topup(services)
    data = AdminCB(section="topups", action="ok", id=payment.id)
    await dispatcher.feed_update(ctx.bot, _callback(ADMIN_ID, data))
    await dispatcher.feed_update(ctx.bot, _callback(ADMIN_ID, data))
    answers = [m for m in bot_session.requests if isinstance(m, AnswerCallbackQuery)]
    assert any("Already processed" in (a.text or "") for a in answers)
    assert await _topup_count(services) == 1
    assert await _balance(services) == 50_000


async def test_approve_with_other_amount(ctx: AppContext, services: Services, dispatcher: Dispatcher) -> None:
    payment = await _pending_topup(services)
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="topups", action="amt", id=payment.id))
    )
    await dispatcher.feed_update(ctx.bot, _text(ADMIN_ID, "abc"))
    assert await _balance(services) == 0
    await dispatcher.feed_update(ctx.bot, _text(ADMIN_ID, "45 000"))
    assert await _balance(services) == 45_000
    await services.session.refresh(payment)
    assert payment.amount == 45_000
    assert payment.status is PaymentStatus.SUCCEEDED


async def test_reject_with_reason(
    ctx: AppContext, services: Services, dispatcher: Dispatcher, bot_session: RecordingSession
) -> None:
    payment = await _pending_topup(services)
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="topups", action="no", id=payment.id))
    )
    await dispatcher.feed_update(ctx.bot, _text(ADMIN_ID, "Pul kelmadi"))
    services.session.expire_all()
    await services.session.refresh(payment)
    assert payment.status is PaymentStatus.CANCELLED
    assert payment.cancel_reason == "Pul kelmadi"
    assert any("Pul kelmadi" in t for t in bot_session.sent_texts())


async def test_non_admin_cannot_approve(ctx: AppContext, services: Services, dispatcher: Dispatcher) -> None:
    payment = await _pending_topup(services)
    await dispatcher.feed_update(
        ctx.bot, _callback(1001, AdminCB(section="topups", action="ok", id=payment.id))
    )
    assert await _balance(services) == 0


async def test_pending_list(
    ctx: AppContext, services: Services, dispatcher: Dispatcher, bot_session: RecordingSession
) -> None:
    payment = await _pending_topup(services)
    await dispatcher.feed_update(ctx.bot, _callback(ADMIN_ID, AdminCB(section="topups"), photo=False))
    texts = " ".join(str(getattr(m, "text", "")) for m in bot_session.requests)
    assert payment.public_id in texts


async def test_add_card_validates_number(ctx: AppContext, services: Services, dispatcher: Dispatcher) -> None:
    await register(services, ADMIN_ID)
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="settings", action="cardadd"), photo=False)
    )
    await dispatcher.feed_update(ctx.bot, _text(ADMIN_ID, "Humo | 1234 | ALI"))
    assert await services.config.get("topup_cards") == []
    await dispatcher.feed_update(ctx.bot, _text(ADMIN_ID, "Humo | 9860 1234 1234 1234 | ALI VALIYEV"))
    services.ctx.settings_cache.invalidate()
    cards = await services.config.get("topup_cards")
    assert cards == [{"label": "Humo", "number": "9860123412341234", "holder": "ALI VALIYEV"}]
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="settings", action="carddel", extra="0"), photo=False)
    )
    services.ctx.settings_cache.invalidate()
    assert await services.config.get("topup_cards") == []


async def test_set_limits(ctx: AppContext, services: Services, dispatcher: Dispatcher) -> None:
    await register(services, ADMIN_ID)
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="settings", action="limits"), photo=False)
    )
    await dispatcher.feed_update(ctx.bot, _text(ADMIN_ID, "10000 5000"))  # min > max: rejected
    services.ctx.settings_cache.invalidate()
    assert await services.config.get("topup_min") == 5_000
    await dispatcher.feed_update(ctx.bot, _text(ADMIN_ID, "10 000 2 000 000"))
    services.ctx.settings_cache.invalidate()
    assert await services.config.get("topup_min") == 10_000
    assert await services.config.get("topup_max") == 2_000_000


async def test_balance_adjustment_requires_reason(
    ctx: AppContext, services: Services, dispatcher: Dispatcher
) -> None:
    await register(services)
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="users", action="adjust", id=1001), photo=False)
    )
    await dispatcher.feed_update(ctx.bot, _text(ADMIN_ID, "+15000"))
    assert await _balance(services) == 0
    await dispatcher.feed_update(ctx.bot, _text(ADMIN_ID, "+15000 compensation for delay"))
    assert await _balance(services) == 15_000
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="users", action="adjust", id=1001), photo=False)
    )
    await dispatcher.feed_update(ctx.bot, _text(ADMIN_ID, "-20000 mistake"))  # more than balance
    assert await _balance(services) == 15_000
    tx = (
        await services.session.execute(
            select(Transaction).where(Transaction.type == TransactionType.ADJUSTMENT)
        )
    ).scalar_one()
    assert tx.wallet_delta == 15_000
    assert "compensation" in tx.description
