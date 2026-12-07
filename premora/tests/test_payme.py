"""Payme Merchant API (JSON-RPC webhook): auth, the Check/Create/Perform/Cancel cycle, idempotency,
timeouts and the refund guard. Payme always gets HTTP 200; errors travel in the JSON-RPC body."""

from __future__ import annotations

import base64
import dataclasses
import time
from collections.abc import AsyncIterator
from typing import Any

import pytest
from pydantic import SecretStr
from sqlalchemy import func, select

from app.config import Settings
from app.database.models import (
    Payment,
    PaymentMethod,
    PaymentStatus,
    Transaction,
    TransactionType,
    User,
)
from app.payments.payme import PaymeMerchant, PaymeProvider
from app.services.container import AppContext, Services
from tests.conftest import ApiClient, register

KEY = "test-payme-key"  # fake key for tests
HOUR_MS = 3_600_000


@pytest.fixture
def payme_ctx(ctx: AppContext, settings: Settings) -> AppContext:
    keyed = settings.model_copy(
        update={
            "payme_merchant_id": "65f0c0ffee",
            "payme_key": SecretStr(KEY),
            "webapp_url": "https://shop.example/app/",
        }
    )
    return dataclasses.replace(ctx, settings=keyed)


@pytest.fixture
async def psvc(payme_ctx: AppContext) -> AsyncIterator[Services]:
    async with payme_ctx.session_factory() as session:
        yield Services(session, payme_ctx)


@pytest.fixture
async def papi(payme_ctx: AppContext) -> AsyncIterator[ApiClient]:
    from aiohttp.test_utils import TestClient, TestServer

    from app.web.server import build_web_app

    async with TestClient(TestServer(build_web_app(payme_ctx))) as client:
        yield ApiClient(client)


def _auth(key: str = KEY) -> dict[str, str]:
    token = base64.b64encode(f"Paycom:{key}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


async def rpc(api: ApiClient, method: str, params: dict[str, Any], *, key: str = KEY) -> dict[str, Any]:
    r = await api.client.post(
        "/payments/payme", json={"id": 7, "method": method, "params": params}, headers=_auth(key)
    )
    assert r.status == 200
    body = dict(await r.json())
    assert body["id"] == 7
    return body


async def _topup(services: Services, amount: int = 50_000) -> Payment:
    await register(services)
    payment, _ = await services.topups.create(1001, amount, PaymentMethod.PAYME)
    return payment


def _now() -> int:
    return int(time.time() * 1000)


def _create(payment: Payment, tx: str = "pm-tx-1", *, at: int | None = None) -> dict[str, Any]:
    return {
        "id": tx,
        "time": at or _now(),
        "amount": payment.amount * 100,
        "account": {"topup_id": payment.public_id},
    }


async def _balance(services: Services, user_id: int = 1001) -> int:
    stmt = select(User.balance).where(User.user_id == user_id)
    return int((await services.session.execute(stmt)).scalar_one())


async def _stored(services: Services, payment_id: int) -> Payment:
    stmt = select(Payment).where(Payment.id == payment_id).execution_options(populate_existing=True)
    return (await services.session.execute(stmt)).scalar_one()


async def _topup_txs(services: Services) -> int:
    stmt = select(func.count()).where(Transaction.type == TransactionType.TOPUP)
    return int((await services.session.execute(stmt)).scalar_one())


def test_checkout_url(payme_ctx: AppContext) -> None:
    provider = PaymeProvider(payme_ctx.settings)
    payment = Payment(public_id="TP123", amount=50_000, expires_at=None)
    url = provider.instructions(payment, {}).url
    assert url is not None and url.startswith("https://checkout.paycom.uz/")
    decoded = base64.b64decode(url.rsplit("/", 1)[1]).decode()
    assert decoded == "m=65f0c0ffee;ac.topup_id=TP123;a=5000000;c=https://shop.example/app/#/wallet"
    test_mode = PaymeProvider(payme_ctx.settings.model_copy(update={"payme_test_mode": True}))
    assert (test_mode.instructions(payment, {}).url or "").startswith("https://checkout.test.paycom.uz/")


async def test_payme_method_enabled_with_keys(psvc: Services, services: Services) -> None:
    assert PaymentMethod.PAYME in await psvc.topups.enabled_methods()
    assert PaymentMethod.PAYME not in await services.topups.enabled_methods()


async def test_payme_bad_auth(papi: ApiClient, psvc: Services) -> None:
    payment = await _topup(psvc)
    body = await rpc(papi, "CheckPerformTransaction", _create(payment), key="wrong")
    assert body["error"]["code"] == -32504
    r = await papi.client.post("/payments/payme", json={"id": 7, "method": "CheckTransaction", "params": {}})
    assert (await r.json())["error"]["code"] == -32504


async def test_payme_full_flow(papi: ApiClient, psvc: Services) -> None:
    payment = await _topup(psvc)
    params = _create(payment)
    check = await rpc(papi, "CheckPerformTransaction", {k: params[k] for k in ("amount", "account")})
    assert check["result"] == {"allow": True}

    created = (await rpc(papi, "CreateTransaction", params))["result"]
    assert created["state"] == 1 and created["transaction"] == str(payment.id)

    performed = (await rpc(papi, "PerformTransaction", {"id": "pm-tx-1"}))["result"]
    assert performed["state"] == 2 and performed["perform_time"] > 0
    assert await _balance(psvc) == 50_000

    status = (await rpc(papi, "CheckTransaction", {"id": "pm-tx-1"}))["result"]
    assert status["state"] == 2
    assert status["create_time"] == created["create_time"]
    assert status["perform_time"] == performed["perform_time"]
    assert status["cancel_time"] == 0 and status["reason"] is None

    stored = await _stored(psvc, payment.id)
    assert stored.status is PaymentStatus.SUCCEEDED
    assert stored.provider == "payme" and stored.provider_tx_id == "pm-tx-1"

    statement = (await rpc(papi, "GetStatement", {"from": 0, "to": _now() + HOUR_MS}))["result"]
    [row] = statement["transactions"]
    assert row["id"] == "pm-tx-1" and row["amount"] == 5_000_000 and row["state"] == 2
    assert row["account"] == {"topup_id": payment.public_id}


async def test_payme_create_is_idempotent(papi: ApiClient, psvc: Services) -> None:
    payment = await _topup(psvc)
    first = (await rpc(papi, "CreateTransaction", _create(payment)))["result"]
    second = (await rpc(papi, "CreateTransaction", _create(payment)))["result"]
    assert first == second


async def test_payme_wrong_amount(papi: ApiClient, psvc: Services) -> None:
    payment = await _topup(psvc)
    params = _create(payment) | {"amount": payment.amount * 100 - 1}
    assert (await rpc(papi, "CheckPerformTransaction", params))["error"]["code"] == -31001
    assert (await rpc(papi, "CreateTransaction", params))["error"]["code"] == -31001


async def test_payme_unknown_account(papi: ApiClient, psvc: Services) -> None:
    payment = await _topup(psvc)
    params = _create(payment) | {"account": {"topup_id": "TPNOPE"}}
    body = await rpc(papi, "CheckPerformTransaction", params)
    assert body["error"]["code"] == -31050
    assert set(body["error"]["message"]) == {"ru", "uz", "en"}
    assert (await rpc(papi, "CheckPerformTransaction", {"amount": 100}))["error"]["code"] == -31050


async def test_payme_rejects_card_topup(papi: ApiClient, psvc: Services) -> None:
    await register(psvc)
    await psvc.config.set("topup_cards", [{"label": "Humo", "number": "9860123412341234"}], actor_id=None)
    payment, _ = await psvc.topups.create(1001, 50_000, PaymentMethod.CARD_TRANSFER)
    body = await rpc(papi, "CheckPerformTransaction", _create(payment))
    assert body["error"]["code"] == -31050


async def test_payme_perform_is_idempotent(papi: ApiClient, psvc: Services) -> None:
    payment = await _topup(psvc)
    await rpc(papi, "CreateTransaction", _create(payment))
    first = (await rpc(papi, "PerformTransaction", {"id": "pm-tx-1"}))["result"]
    second = (await rpc(papi, "PerformTransaction", {"id": "pm-tx-1"}))["result"]
    assert first == second
    assert await _balance(psvc) == 50_000
    assert await _topup_txs(psvc) == 1


async def test_payme_perform_unknown_transaction(papi: ApiClient, psvc: Services) -> None:
    assert (await rpc(papi, "PerformTransaction", {"id": "nope"}))["error"]["code"] == -31003
    assert (await rpc(papi, "CheckTransaction", {"id": "nope"}))["error"]["code"] == -31003


async def test_payme_create_other_tx_for_same_topup(papi: ApiClient, psvc: Services) -> None:
    payment = await _topup(psvc)
    await rpc(papi, "CreateTransaction", _create(payment, "pm-tx-1"))
    body = await rpc(papi, "CreateTransaction", _create(payment, "pm-tx-2"))
    assert body["error"]["code"] == -31050


async def test_payme_cancel_before_perform(papi: ApiClient, psvc: Services) -> None:
    payment = await _topup(psvc)
    await rpc(papi, "CreateTransaction", _create(payment))
    cancelled = (await rpc(papi, "CancelTransaction", {"id": "pm-tx-1", "reason": 3}))["result"]
    assert cancelled["state"] == -1 and cancelled["cancel_time"] > 0
    again = (await rpc(papi, "CancelTransaction", {"id": "pm-tx-1", "reason": 3}))["result"]
    assert again == cancelled
    stored = await _stored(psvc, payment.id)
    assert stored.status is PaymentStatus.CANCELLED
    assert (await rpc(papi, "PerformTransaction", {"id": "pm-tx-1"}))["error"]["code"] == -31008
    status = (await rpc(papi, "CheckTransaction", {"id": "pm-tx-1"}))["result"]
    assert status["state"] == -1 and status["reason"] == 3


async def test_payme_cancel_after_perform_refunds(papi: ApiClient, psvc: Services) -> None:
    payment = await _topup(psvc)
    await rpc(papi, "CreateTransaction", _create(payment))
    await rpc(papi, "PerformTransaction", {"id": "pm-tx-1"})
    cancelled = (await rpc(papi, "CancelTransaction", {"id": "pm-tx-1", "reason": 5}))["result"]
    assert cancelled["state"] == -2
    assert await _balance(psvc) == 0
    stored = await _stored(psvc, payment.id)
    assert stored.status is PaymentStatus.REFUNDED
    assert stored.refunded_at is not None


async def test_payme_cancel_after_perform_spent(papi: ApiClient, psvc: Services) -> None:
    payment = await _topup(psvc)
    await rpc(papi, "CreateTransaction", _create(payment))
    await rpc(papi, "PerformTransaction", {"id": "pm-tx-1"})
    user = await psvc.users.repo.get_for_update(1001)
    assert user is not None
    user.balance = 10_000  # most of the top-up was already spent
    await psvc.session.commit()
    body = await rpc(papi, "CancelTransaction", {"id": "pm-tx-1", "reason": 5})
    assert body["error"]["code"] == -31007
    assert await _balance(psvc) == 10_000
    status = (await rpc(papi, "CheckTransaction", {"id": "pm-tx-1"}))["result"]
    assert status["state"] == 2


async def test_payme_create_too_old(papi: ApiClient, psvc: Services) -> None:
    payment = await _topup(psvc)
    body = await rpc(papi, "CreateTransaction", _create(payment, at=_now() - 13 * HOUR_MS))
    assert body["error"]["code"] == -31008


async def test_payme_timeout(payme_ctx: AppContext, psvc: Services) -> None:
    payment = await _topup(psvc)
    now = _now()
    merchant = PaymeMerchant(psvc.session, payme_ctx, clock=lambda: now)
    created = await merchant.handle({"id": 1, "method": "CreateTransaction", "params": _create(payment)})
    assert created["result"]["state"] == 1

    later = PaymeMerchant(psvc.session, payme_ctx, clock=lambda: now + 12 * HOUR_MS + 1)
    body = await later.handle({"id": 2, "method": "PerformTransaction", "params": {"id": "pm-tx-1"}})
    assert body["error"]["code"] == -31008
    status = await later.handle({"id": 3, "method": "CheckTransaction", "params": {"id": "pm-tx-1"}})
    assert status["result"]["state"] == -1 and status["result"]["reason"] == 4
    assert await _balance(psvc) == 0


async def test_payme_unknown_method(papi: ApiClient) -> None:
    assert (await rpc(papi, "DoSomething", {}))["error"]["code"] == -32601
    r = await papi.client.post("/payments/payme", data=b"{not json", headers=_auth())
    assert r.status == 200 and (await r.json())["error"]["code"] == -32700


async def test_payme_route_absent_without_keys(api: ApiClient) -> None:
    r = await api.client.post("/payments/payme", json={"id": 1, "method": "CheckTransaction"})
    assert r.status == 404
