"""Mini App API foundation: auth, profile, catalog, errors, rate limits."""

from __future__ import annotations

from app.services.container import Services
from tests.conftest import ApiClient, make_product, register


async def test_me_requires_auth(api: ApiClient) -> None:
    r = await api.get("/api/app/me")
    assert r.status == 401
    assert (await r.json())["error"]["code"] == "unauthorized"


async def test_me_rejects_forged_init_data(api: ApiClient) -> None:
    api.login(1001, bot_token="999:OTHER")
    r = await api.get("/api/app/me")
    assert r.status == 401


async def test_me_creates_user_and_returns_balance(api: ApiClient, services: Services) -> None:
    r = await api.login(1001).get("/api/app/me")
    assert r.status == 200
    body = await r.json()
    assert body["id"] == 1001
    assert body["balance"] == 0
    assert body["currency"] == "UZS"
    assert body["language"] == "en"
    assert body["topup"]["min"] == 5000
    assert body["topup"]["max"] == 10_000_000
    assert body["topup"]["presets"] == [20_000, 50_000, 100_000, 200_000, 500_000]
    assert body["topup"]["methods"] == []
    user = await services.users.repo.get(1001)
    assert user is not None and user.username == "alice"


async def test_me_attributes_start_param(api: ApiClient, services: Services) -> None:
    await services.referrals.create_source("birthday", "Birthday bot", None, actor_id=1)
    r = await api.login(1001, start_param="source_birthday").get("/api/app/me")
    assert r.status == 200
    services.session.expire_all()
    user = await services.users.repo.get(1001)
    assert user is not None and user.referral_source_id is not None


async def test_banned_user_gets_403(api: ApiClient, services: Services) -> None:
    user = await register(services, 1001)
    user.is_blocked = True
    await services.session.commit()
    r = await api.login(1001).get("/api/app/me")
    assert r.status == 403
    assert (await r.json())["error"]["code"] == "banned"


async def test_patch_language(api: ApiClient) -> None:
    api.login(1001)
    r = await api.patch("/api/app/me", json={"language": "ru"})
    assert r.status == 200
    assert (await r.json())["language"] == "ru"
    r = await api.patch("/api/app/me", json={"language": "xx"})
    assert r.status == 400
    assert (await r.json())["error"]["code"] == "validation"


async def test_errors_are_translated(api: ApiClient) -> None:
    api.login(1001, lang="uz")
    r = await api.patch("/api/app/me", json={"language": "xx"})
    assert "Qiymatni tekshirib" in (await r.json())["error"]["message"]


async def test_catalog_lists_active_variants_only(api: ApiClient, services: Services) -> None:
    product, variant = await make_product(services, price=10_250)
    hidden = await services.products.add_variant(
        product.id, name="50 Stars", quantity=50, price=6000, fulfillment_data=None, actor_id=1
    )
    await services.products.toggle_variant(hidden.id, actor_id=1)
    r = await api.login(1001).get("/api/app/catalog")
    assert r.status == 200
    body = await r.json()
    stars = next(c for c in body["categories"] if c["slug"] == "stars")
    variants = stars["products"][0]["variants"]
    assert [v["id"] for v in variants] == [variant.id]
    assert variants[0]["price"] == 10_250
    assert variants[0]["quantity"] == 100
    assert variants[0]["popular"] is False


async def test_rate_limit(api: ApiClient) -> None:
    api.login(1001)
    statuses = [(await api.get("/api/app/me")).status for _ in range(61)]
    assert statuses[:60] == [200] * 60
    assert statuses[60] == 429


async def test_maintenance_returns_503(api: ApiClient, services: Services) -> None:
    await services.config.set("maintenance_mode", True, actor_id=None)
    r = await api.login(1001).get("/api/app/me")
    assert r.status == 503
    assert (await r.json())["error"]["code"] == "maintenance"


async def test_wallet_returns_balance_and_recent_transactions(api: ApiClient, services: Services) -> None:
    from tests.conftest import ADMIN_ID

    await register(services, 1001)
    await services.wallet.adjust(1001, 50_000, reason="welcome bonus", actor_id=ADMIN_ID)
    await services.wallet.adjust(1001, -20_000, reason="correction", actor_id=ADMIN_ID)
    await register(services, 1002)
    await services.wallet.adjust(1002, 7_000, reason="other user", actor_id=ADMIN_ID)

    r = await api.login(1001).get("/api/app/wallet")
    assert r.status == 200
    body = await r.json()
    assert body["balance"] == 30_000 and body["currency"] == "UZS"
    assert [(t["type"], t["amount"], t["delta"], t["balance_after"]) for t in body["transactions"]] == [
        ("ADJUSTMENT", 20_000, -20_000, 30_000),
        ("ADJUSTMENT", 50_000, 50_000, 50_000),
    ]
    assert all(
        set(t) == {"id", "type", "amount", "delta", "balance_after", "created_at"}
        for t in body["transactions"]
    )


async def test_wallet_requires_auth(api: ApiClient) -> None:
    assert (await api.get("/api/app/wallet")).status == 401
