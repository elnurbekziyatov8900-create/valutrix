"""Wallet top-ups: card transfer with receipt + admin review, limits, expiry, idempotent credit."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from aiohttp import FormData
from sqlalchemy import func, select

from app.database.models import PaymentMethod, PaymentStatus, Transaction, TransactionType, utcnow
from app.services.container import AppContext, Services
from app.services.errors import ValidationError
from tests.conftest import ApiClient, RecordingSession, register

CARDS = [{"label": "Humo", "number": "9860123412341234", "holder": "ALI VALIYEV"}]
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


async def _cards(services: Services) -> None:
    await services.config.set("topup_cards", CARDS, actor_id=None)


async def _new_topup(api: ApiClient) -> dict[str, Any]:
    r = await api.post("/api/app/topups", json={"amount": 50_000, "method": "CARD_TRANSFER"})
    return dict(await r.json())


async def _topups(services: Services, user_id: int) -> int:
    stmt = select(func.count()).where(
        Transaction.user_id == user_id, Transaction.type == TransactionType.TOPUP
    )
    return int((await services.session.execute(stmt)).scalar_one())


async def test_create_card_topup(services: Services) -> None:
    await register(services)
    await _cards(services)
    payment, instructions = await services.topups.create(1001, 50_000, PaymentMethod.CARD_TRANSFER)
    assert payment.status is PaymentStatus.PENDING
    assert payment.method is PaymentMethod.CARD_TRANSFER
    assert payment.amount == 50_000
    assert payment.currency == "UZS"
    assert instructions.kind == "card"
    assert instructions.cards == CARDS
    assert payment.expires_at is not None
    assert timedelta(minutes=119) < payment.expires_at - utcnow() <= timedelta(minutes=120)


@pytest.mark.parametrize("amount", [4_999, 10_000_001, 0])
async def test_amount_bounds(services: Services, amount: int) -> None:
    await register(services)
    await _cards(services)
    with pytest.raises(ValidationError) as err:
        await services.topups.create(1001, amount, PaymentMethod.CARD_TRANSFER)
    assert err.value.i18n_key == "error.topup_amount"


async def test_card_disabled_without_cards(services: Services) -> None:
    await register(services)
    with pytest.raises(ValidationError) as err:
        await services.topups.create(1001, 50_000, PaymentMethod.CARD_TRANSFER)
    assert err.value.i18n_key == "error.topup_method"


async def test_reuses_open_card_topup(services: Services) -> None:
    await register(services)
    await _cards(services)
    first, _ = await services.topups.create(1001, 50_000, PaymentMethod.CARD_TRANSFER)
    second, _ = await services.topups.create(1001, 20_000, PaymentMethod.CARD_TRANSFER)
    assert second.public_id == first.public_id


async def test_topup_endpoint_and_me_methods(api: ApiClient, services: Services) -> None:
    await _cards(services)
    api.login(1001)
    me = await (await api.get("/api/app/me")).json()
    assert me["topup"]["methods"] == ["CARD_TRANSFER"]
    r = await api.post("/api/app/topups", json={"amount": 50_000, "method": "CARD_TRANSFER"})
    assert r.status == 200
    body = await r.json()
    assert body["status"] == "pending"
    assert body["amount"] == 50_000
    assert body["instructions"]["kind"] == "card"
    assert body["instructions"]["cards"][0]["number"] == "9860123412341234"
    r = await api.get(f"/api/app/topups/{body['id']}")
    assert (await r.json())["id"] == body["id"]


async def test_receipt_rejects_non_image(api: ApiClient, services: Services) -> None:
    await _cards(services)
    api.login(1001)
    topup = await _new_topup(api)
    form = FormData()
    form.add_field("file", b"hello world, not an image", filename="r.txt", content_type="text/plain")
    r = await api.post(f"/api/app/topups/{topup['id']}/receipt", data=form)
    assert r.status == 415


async def test_receipt_too_large(api: ApiClient, services: Services) -> None:
    await _cards(services)
    api.login(1001)
    topup = await _new_topup(api)
    form = FormData()
    form.add_field("file", PNG + b"\x00" * (10 * 1024 * 1024), filename="r.png", content_type="image/png")
    r = await api.post(f"/api/app/topups/{topup['id']}/receipt", data=form)
    assert r.status == 413


async def test_receipt_sends_photo_to_admins(
    api: ApiClient, services: Services, bot_session: RecordingSession
) -> None:
    await _cards(services)
    api.login(1001)
    topup = await _new_topup(api)
    form = FormData()
    form.add_field("file", PNG, filename="r.png", content_type="image/png")
    r = await api.post(f"/api/app/topups/{topup['id']}/receipt", data=form)
    assert r.status == 200
    assert (await r.json())["status"] == "review"
    photos = bot_session.sent_photos()
    assert len(photos) == 1
    assert "50 000 so'm" in (photos[0].caption or "")
    assert photos[0].reply_markup is not None
    payment = await services.topups.get_for_user(topup["id"], 1001)
    assert payment.receipt_file_id is not None


async def test_cancel_by_user(api: ApiClient, services: Services) -> None:
    await _cards(services)
    api.login(1001)
    topup = await _new_topup(api)
    r = await api.post(f"/api/app/topups/{topup['id']}/cancel")
    assert (await r.json())["status"] == "cancelled"


async def test_expire_skips_reviewed(services: Services) -> None:
    await register(services)
    await register(services, 1002, username="bob_x")
    await _cards(services)
    stale, _ = await services.topups.create(1001, 50_000, PaymentMethod.CARD_TRANSFER)
    reviewed, _ = await services.topups.create(1002, 50_000, PaymentMethod.CARD_TRANSFER)
    reviewed.receipt_file_id = "photo-1"
    past = utcnow() - timedelta(minutes=1)
    stale.expires_at = past
    reviewed.expires_at = past
    await services.session.commit()
    expired = await services.topups.expire_stale()
    assert [p.public_id for p in expired] == [stale.public_id]
    await services.session.refresh(reviewed)
    assert reviewed.status is PaymentStatus.PENDING


async def test_credit_is_idempotent(services: Services, ctx: AppContext) -> None:
    await register(services)
    await _cards(services)
    payment, _ = await services.topups.create(1001, 50_000, PaymentMethod.CARD_TRANSFER)
    assert await services.topups.credit(payment.id, 50_000, actor_id=1) is True
    assert await services.topups.credit(payment.id, 50_000, actor_id=1) is False
    user = await services.users.repo.get(1001)
    assert user is not None and user.balance == 50_000
    assert await _topups(services, 1001) == 1
    assert any("50 000 so'm" in t for t in ctx.bot.session.sent_texts())  # type: ignore[attr-defined]


async def test_reject_notifies_user(services: Services, ctx: AppContext) -> None:
    await register(services)
    await _cards(services)
    payment, _ = await services.topups.create(1001, 50_000, PaymentMethod.CARD_TRANSFER)
    assert await services.topups.reject(payment.id, actor_id=1, reason="No money arrived") is True
    assert await services.topups.reject(payment.id, actor_id=1, reason="again") is False
    await services.session.refresh(payment)
    assert payment.status is PaymentStatus.CANCELLED
    assert payment.cancel_reason == "No money arrived"
    assert any("No money arrived" in t for t in ctx.bot.session.sent_texts())  # type: ignore[attr-defined]


async def test_user_cannot_read_other_users_topup(api: ApiClient, services: Services) -> None:
    await register(services, 2002, username="bob_x")
    await _cards(services)
    payment, _ = await services.topups.create(2002, 50_000, PaymentMethod.CARD_TRANSFER)
    r = await api.login(1001).get(f"/api/app/topups/{payment.public_id}")
    assert r.status == 404


async def test_receipt_body_is_read_before_a_db_session_opens(
    api: ApiClient, services: Services, ctx: AppContext
) -> None:
    """A slow upload must not hold a database connection while its bytes trickle in."""
    import asyncio

    await _cards(services)
    api.login(1001)
    topup = await _new_topup(api)

    real_factory = ctx.session_factory
    open_sessions = 0

    class CountingSession:
        def __init__(self) -> None:
            self.inner = real_factory()

        async def __aenter__(self):  # type: ignore[no-untyped-def]
            nonlocal open_sessions
            open_sessions += 1
            return await self.inner.__aenter__()

        async def __aexit__(self, *exc: Any) -> None:
            nonlocal open_sessions
            open_sessions -= 1
            await self.inner.__aexit__(*exc)

    ctx.session_factory = CountingSession  # type: ignore[assignment]
    seen_while_streaming: list[int] = []
    boundary = "premoraboundary"
    head = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="r.png"\r\n'
        "Content-Type: image/png\r\n\r\n"
    ).encode()

    async def body():  # type: ignore[no-untyped-def]
        yield head + PNG[:8]
        await asyncio.sleep(0.3)
        seen_while_streaming.append(open_sessions)
        yield PNG[8:] + f"\r\n--{boundary}--\r\n".encode()

    try:
        r = await api.post(
            f"/api/app/topups/{topup['id']}/receipt",
            data=body(),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
    finally:
        ctx.session_factory = real_factory
    assert r.status == 200
    assert seen_while_streaming == [0]


async def test_receipt_is_sent_to_admins_without_holding_the_row_lock(
    api: ApiClient, services: Services, ctx: AppContext
) -> None:
    """The Telegram upload is slow; other writers must be able to lock the top-up meanwhile."""
    from sqlalchemy.exc import DBAPIError

    from app.database.models import Payment

    await _cards(services)
    api.login(1001)
    topup = await _new_topup(api)
    real_send = ctx.notifier.topup_for_review
    locked_elsewhere: list[bool] = []

    async def probing_send(payment, user, photo):  # type: ignore[no-untyped-def]
        async with ctx.session_factory() as other:
            stmt = select(Payment.id).where(Payment.public_id == topup["id"]).with_for_update(nowait=True)
            try:
                await other.execute(stmt)
                locked_elsewhere.append(False)
            except DBAPIError:
                locked_elsewhere.append(True)
            await other.rollback()
        return await real_send(payment, user, photo)

    ctx.notifier.topup_for_review = probing_send  # type: ignore[method-assign]
    form = FormData()
    form.add_field("file", PNG, filename="r.png", content_type="image/png")
    r = await api.post(f"/api/app/topups/{topup['id']}/receipt", data=form)
    assert r.status == 200
    assert locked_elsewhere == [False]
