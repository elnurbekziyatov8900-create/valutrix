"""Click QR top-ups: the customer pays the shop's Click QR (indoor.click.uz) in the Click app, uploads
the Click receipt, and an administrator confirms the payment in Click Business before the wallet is
credited. The amount of each open top-up is unique so the admin can match it to one payment."""

from __future__ import annotations

from typing import Any

import pytest
from aiogram import Dispatcher
from aiohttp import FormData
from sqlalchemy import select

from app.database.models import Payment, PaymentMethod, PaymentStatus
from app.keyboards.callbacks import AdminCB
from app.payments.click_qr import click_qr_url
from app.services.container import AppContext, Services
from app.services.errors import ValidationError
from tests.conftest import ADMIN_ID, ApiClient, RecordingSession, register
from tests.test_admin_topups import _balance, _callback, _text

LINK = "https://indoor.click.uz/pay?id=0000042&t=0"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


async def _enable(services: Services) -> None:
    await services.config.set("topup_click_qr", LINK, actor_id=None)


async def _create(services: Services, user_id: int, amount: int = 50_000):  # type: ignore[no-untyped-def]
    await register(services, user_id)
    payment, instructions = await services.topups.create(user_id, amount, PaymentMethod.CLICK_QR)
    return payment, instructions


async def _upload(api: ApiClient, topup_id: str, image: bytes = PNG) -> Any:
    form = FormData()
    form.add_field("file", image, filename="r.png", content_type="image/png")
    return await api.post(f"/api/app/topups/{topup_id}/receipt", data=form)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (LINK, LINK),
        ("  https://indoor.click.uz/pay?id=0000042  ", LINK),
        ("indoor.click.uz/pay?t=0&id=0000042", LINK),
        ("0000042", LINK),
        ("http://indoor.click.uz/pay?id=0000042&t=0", LINK),
        ("https://indoor.click.uz/pay?id=12a", None),
        ("https://evil.example/pay?id=0000042", None),
        ("https://indoor.click.uz.evil.example/pay?id=0000042", None),
        ("https://indoor.click.uz/other?id=0000042", None),
        ("javascript:alert(1)", None),
        ("", None),
    ],
)
def test_link_is_normalised(text: str, expected: str | None) -> None:
    assert click_qr_url(text) == expected


async def test_off_until_the_admin_sets_the_link(api: ApiClient, services: Services) -> None:
    with pytest.raises(ValidationError) as err:
        await _create(services, 1001)
    assert err.value.i18n_key == "error.topup_method"
    await _enable(services)
    services.ctx.settings_cache.invalidate()
    me = await (await api.login(1002).get("/api/app/me")).json()
    assert me["topup"]["methods"] == ["CLICK_QR"]


async def test_create_returns_the_link_and_exact_amount(api: ApiClient, services: Services) -> None:
    await _enable(services)
    r = await api.login(1001).post("/api/app/topups", json={"amount": 50_000, "method": "CLICK_QR"})
    body = await r.json()
    assert r.status == 200
    assert body["method"] == "CLICK_QR"
    assert body["status"] == "pending"
    assert body["amount"] == 50_000
    assert body["instructions"]["kind"] == "click_qr"
    assert body["instructions"]["url"] == LINK
    assert body["expires_at"] is not None


async def test_open_amounts_are_unique(services: Services) -> None:
    await _enable(services)
    first, _ = await _create(services, 1001)
    second, _ = await _create(services, 1002)
    third, _ = await _create(services, 1003)
    assert [first.amount, second.amount, third.amount] == [50_000, 50_001, 50_002]
    assert second.provider_data["requested"] == 50_000
    await services.topups.cancel_by_user(first.public_id, 1001)
    fourth, _ = await _create(services, 1004)
    assert fourth.amount == 50_000


async def test_same_user_gets_the_open_topup_back(services: Services) -> None:
    await _enable(services)
    first, _ = await _create(services, 1001)
    again, _ = await _create(services, 1001, 70_000)
    assert again.public_id == first.public_id


async def test_receipt_goes_to_admins_with_what_to_check(
    api: ApiClient, services: Services, bot_session: RecordingSession
) -> None:
    await _enable(services)
    topup = await (
        await api.login(1001).post("/api/app/topups", json={"amount": 50_000, "method": "CLICK_QR"})
    ).json()
    r = await _upload(api, topup["id"])
    assert r.status == 200
    assert (await r.json())["status"] == "review"
    caption = bot_session.sent_photos()[0].caption or ""
    assert "Click QR" in caption
    assert "50 000 so'm" in caption
    assert "Click Business" in caption


async def test_a_receipt_cannot_be_used_twice(
    api: ApiClient, services: Services, bot_session: RecordingSession
) -> None:
    await _enable(services)
    first = await (
        await api.login(1001).post("/api/app/topups", json={"amount": 50_000, "method": "CLICK_QR"})
    ).json()
    assert (await _upload(api, first["id"])).status == 200
    second = await (
        await api.login(1002).post("/api/app/topups", json={"amount": 50_000, "method": "CLICK_QR"})
    ).json()
    r = await _upload(api, second["id"])
    assert r.status == 400
    assert (await r.json())["error"]["code"] == "receipt_duplicate"
    assert len(bot_session.sent_photos()) == 1
    assert (await _upload(api, second["id"], PNG + b"other")).status == 200


async def test_admin_approves_a_click_qr_topup(
    ctx: AppContext, services: Services, dispatcher: Dispatcher
) -> None:
    await _enable(services)
    payment, _ = await _create(services, 1001)
    payment.receipt_file_id = "photo-1"
    payment_id = payment.id
    await services.session.commit()
    await register(services, ADMIN_ID)
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="topups", action="ok", id=payment_id))
    )
    assert await _balance(services) == 50_000
    status = await services.session.scalar(select(Payment.status).where(Payment.id == payment_id))
    assert status is PaymentStatus.SUCCEEDED


async def test_admin_sets_and_removes_the_link(
    ctx: AppContext, services: Services, dispatcher: Dispatcher
) -> None:
    await register(services, ADMIN_ID)
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="settings", action="clickqr"), photo=False)
    )
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="settings", action="clickqrset"), photo=False)
    )
    await dispatcher.feed_update(ctx.bot, _text(ADMIN_ID, "https://evil.example/pay?id=1"))
    services.ctx.settings_cache.invalidate()
    assert await services.config.get("topup_click_qr") is None
    await dispatcher.feed_update(ctx.bot, _text(ADMIN_ID, "indoor.click.uz/pay?id=0000042"))
    services.ctx.settings_cache.invalidate()
    assert await services.config.get("topup_click_qr") == LINK
    await dispatcher.feed_update(
        ctx.bot, _callback(ADMIN_ID, AdminCB(section="settings", action="clickqrdel"), photo=False)
    )
    services.ctx.settings_cache.invalidate()
    assert await services.config.get("topup_click_qr") is None
