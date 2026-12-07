"""Click SHOP API: prepare/complete with md5 signatures, amount checks, idempotent completion and
Click-side cancellation."""

from __future__ import annotations

import asyncio
import dataclasses
import hashlib
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from pydantic import SecretStr
from sqlalchemy import func, select

from app.config import Settings
from app.database.models import Payment, PaymentMethod, PaymentStatus, Transaction, TransactionType, User
from app.payments.click import ClickProvider
from app.services.container import AppContext, Services
from tests.conftest import ApiClient, register

SECRET = "test-click-secret"  # fake secret for tests
SERVICE_ID = 4242
MERCHANT_ID = 777


@pytest.fixture
def click_ctx(ctx: AppContext, settings: Settings) -> AppContext:
    keyed = settings.model_copy(
        update={
            "click_service_id": SERVICE_ID,
            "click_merchant_id": MERCHANT_ID,
            "click_secret_key": SecretStr(SECRET),
            "webapp_url": "https://shop.example/app/",
        }
    )
    return dataclasses.replace(ctx, settings=keyed)


@pytest.fixture
async def csvc(click_ctx: AppContext) -> AsyncIterator[Services]:
    async with click_ctx.session_factory() as session:
        yield Services(session, click_ctx)


@pytest.fixture
async def capi(click_ctx: AppContext) -> AsyncIterator[ApiClient]:
    from aiohttp.test_utils import TestClient, TestServer

    from app.web.server import build_web_app

    async with TestClient(TestServer(build_web_app(click_ctx))) as client:
        yield ApiClient(client)


def _fields(payment: Payment, step: int, *, click_trans_id: str = "9001", **over: Any) -> dict[str, str]:
    fields: dict[str, Any] = {
        "click_trans_id": click_trans_id,
        "service_id": SERVICE_ID,
        "click_paydoc_id": "555",
        "merchant_trans_id": payment.public_id,
        "amount": f"{payment.amount}.00",
        "action": step,
        "error": 0,
        "error_note": "Success",
        "sign_time": "2026-12-07 10:00:00",
    }
    if step == 1:
        fields["merchant_prepare_id"] = payment.id
    fields.update(over)
    prepare_id = str(fields.get("merchant_prepare_id", "")) if step == 1 else ""
    raw = (
        f"{fields['click_trans_id']}{fields['service_id']}{SECRET}{fields['merchant_trans_id']}"
        f"{prepare_id}{fields['amount']}{fields['action']}{fields['sign_time']}"
    )
    fields.setdefault("sign_string", hashlib.md5(raw.encode()).hexdigest())  # noqa: S324 - Click's scheme
    return {k: str(v) for k, v in fields.items()}


async def _call(api: ApiClient, step: str, fields: dict[str, str]) -> dict[str, Any]:
    r = await api.client.post(f"/payments/click/{step}", data=fields)
    assert r.status == 200
    return dict(await r.json())


async def _topup(services: Services, amount: int = 50_000) -> Payment:
    await register(services)
    payment, _ = await services.topups.create(1001, amount, PaymentMethod.CLICK)
    return payment


async def _balance(services: Services) -> int:
    return int(
        (await services.session.execute(select(User.balance).where(User.user_id == 1001))).scalar_one()
    )


async def _stored(services: Services, payment_id: int) -> Payment:
    stmt = select(Payment).where(Payment.id == payment_id).execution_options(populate_existing=True)
    return (await services.session.execute(stmt)).scalar_one()


async def _topup_txs(services: Services) -> int:
    stmt = select(func.count()).where(Transaction.type == TransactionType.TOPUP)
    return int((await services.session.execute(stmt)).scalar_one())


def test_click_redirect(click_ctx: AppContext) -> None:
    payment = Payment(public_id="TP123", amount=50_000, expires_at=None)
    url = ClickProvider(click_ctx.settings).instructions(payment, {}).url
    assert url is not None
    parts = urlsplit(url)
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == "https://my.click.uz/services/pay"
    query = {k: v[0] for k, v in parse_qs(parts.query).items()}
    assert query == {
        "service_id": str(SERVICE_ID),
        "merchant_id": str(MERCHANT_ID),
        "amount": "50000",
        "transaction_param": "TP123",
        "return_url": "https://shop.example/app/#/wallet",
    }


async def test_click_enabled_only_with_keys(csvc: Services, services: Services) -> None:
    assert PaymentMethod.CLICK in await csvc.topups.enabled_methods()
    assert PaymentMethod.CLICK not in await services.topups.enabled_methods()


async def test_click_bad_sign(capi: ApiClient, csvc: Services) -> None:
    payment = await _topup(csvc)
    body = await _call(capi, "prepare", _fields(payment, 0, sign_string="0" * 32))
    assert body["error"] == -1


async def test_click_prepare_complete(capi: ApiClient, csvc: Services) -> None:
    payment = await _topup(csvc)
    prepared = await _call(capi, "prepare", _fields(payment, 0))
    assert prepared["error"] == 0
    assert prepared["merchant_prepare_id"] == payment.id
    assert prepared["click_trans_id"] == "9001" and prepared["merchant_trans_id"] == payment.public_id

    done = await _call(capi, "complete", _fields(payment, 1))
    assert done["error"] == 0 and done["merchant_confirm_id"] == payment.id
    assert await _balance(csvc) == 50_000
    stored = await _stored(csvc, payment.id)
    assert stored.status is PaymentStatus.SUCCEEDED
    assert stored.provider == "click" and stored.provider_tx_id == "9001"


async def test_click_amount_mismatch(capi: ApiClient, csvc: Services) -> None:
    payment = await _topup(csvc)
    assert (await _call(capi, "prepare", _fields(payment, 0, amount="49999.00")))["error"] == -2
    assert (await _call(capi, "prepare", _fields(payment, 0, amount="abc")))["error"] == -2


async def test_click_wrong_action_and_unknown_topup(capi: ApiClient, csvc: Services) -> None:
    payment = await _topup(csvc)
    assert (await _call(capi, "prepare", _fields(payment, 0, action=1)))["error"] == -3
    assert (await _call(capi, "prepare", _fields(payment, 0, merchant_trans_id="NOPE")))["error"] == -5
    assert (await _call(capi, "prepare", {"click_trans_id": "1"}))["error"] == -8


async def test_click_complete_unknown_prepare(capi: ApiClient, csvc: Services) -> None:
    payment = await _topup(csvc)
    await _call(capi, "prepare", _fields(payment, 0))
    body = await _call(capi, "complete", _fields(payment, 1, merchant_prepare_id="999999"))
    assert body["error"] == -6
    assert await _balance(csvc) == 0


async def test_click_repeat_complete(capi: ApiClient, csvc: Services) -> None:
    payment = await _topup(csvc)
    await _call(capi, "prepare", _fields(payment, 0))
    assert (await _call(capi, "complete", _fields(payment, 1)))["error"] == 0
    # Click retries complete when our answer was lost: the retry must read as the same success.
    again = await _call(capi, "complete", _fields(payment, 1))
    assert again["error"] == 0 and again["merchant_confirm_id"] == payment.id
    assert await _balance(csvc) == 50_000
    assert await _topup_txs(csvc) == 1
    # A different Click transaction for the already-paid top-up is still refused.
    other = await _call(capi, "complete", _fields(payment, 1, click_trans_id="9002"))
    assert other["error"] == -6


async def test_click_complete_does_not_wait_for_telegram(
    capi: ApiClient, csvc: Services, click_ctx: AppContext
) -> None:
    """Click times out quickly; the user's "credited" message must not delay the webhook answer."""
    payment = await _topup(csvc)
    await _call(capi, "prepare", _fields(payment, 0))
    release = asyncio.Event()
    sent: list[int] = []

    async def stuck_send(user_id: int, text: str, reply_markup: Any = None) -> bool:
        await release.wait()
        sent.append(user_id)
        return True

    click_ctx.notifier.to_user = stuck_send  # type: ignore[method-assign]
    done = await asyncio.wait_for(_call(capi, "complete", _fields(payment, 1)), timeout=3)
    assert done["error"] == 0
    assert await _balance(csvc) == 50_000
    release.set()
    await asyncio.gather(*click_ctx.background_tasks)
    assert sent == [1001]


async def test_click_complete_with_click_error_cancels(capi: ApiClient, csvc: Services) -> None:
    payment = await _topup(csvc)
    await _call(capi, "prepare", _fields(payment, 0))
    body = await _call(capi, "complete", _fields(payment, 1, error="-5017", error_note="Insufficient funds"))
    assert body["error"] == -9
    stored = await _stored(csvc, payment.id)
    assert stored.status is PaymentStatus.CANCELLED
    assert await _balance(csvc) == 0
    assert (await _call(capi, "prepare", _fields(payment, 0)))["error"] == -9


async def test_click_rejects_card_topup(capi: ApiClient, csvc: Services) -> None:
    await register(csvc)
    await csvc.config.set("topup_cards", [{"label": "Humo", "number": "9860123412341234"}], actor_id=None)
    payment, _ = await csvc.topups.create(1001, 50_000, PaymentMethod.CARD_TRANSFER)
    assert (await _call(capi, "prepare", _fields(payment, 0)))["error"] == -5


async def test_click_routes_absent_without_keys(api: ApiClient) -> None:
    assert (await api.client.post("/payments/click/prepare", data={})).status == 404
    assert (await api.client.post("/payments/click/complete", data={})).status == 404
