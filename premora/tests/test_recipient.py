"""Gift recipient check: @username → verified / unverified / invalid."""

from __future__ import annotations

import pytest

from app.services.container import Services
from app.services.username_service import RecipientStatus, UsernameService, clean_username
from tests.conftest import ApiClient, register


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("@Alice_1", "Alice_1"),
        ("  @alice_x ", "alice_x"),
        ("t.me/alice_x", "alice_x"),
        ("https://t.me/bobby", "bobby"),
        ("telegram.me/bobby_", "bobby_"),
        ("ab", None),
        ("1abc", None),
        ("a" * 33, None),
        ("bad name", None),
        ("", None),
    ],
)
def test_clean_username(raw: str, expected: str | None) -> None:
    assert clean_username(raw) == expected


async def test_check_verified_case_insensitive(services: Services) -> None:
    await register(services, 1001, username="Alice")
    result = await UsernameService(services.session).check("@alice")
    assert result.status is RecipientStatus.VERIFIED
    assert result.user_id == 1001
    assert result.username == "Alice"
    assert result.display_name == "Alice"


async def test_check_unverified(services: Services) -> None:
    result = await UsernameService(services.session).check("nobody_here")
    assert result.status is RecipientStatus.UNVERIFIED
    assert result.user_id is None
    assert result.username == "nobody_here"


async def test_check_invalid(services: Services) -> None:
    result = await UsernameService(services.session).check("x!")
    assert result.status is RecipientStatus.INVALID
    assert result.username is None


async def test_check_endpoint(api: ApiClient, services: Services) -> None:
    await register(services, 2002, username="bob_gift")
    api.login(1001)
    r = await api.post("/api/app/recipient/check", json={"username": "@Bob_Gift"})
    assert r.status == 200
    body = await r.json()
    assert body == {
        "status": "verified",
        "username": "bob_gift",
        "display_name": "Alice",
        "has_avatar": True,
    }
    r = await api.post("/api/app/recipient/check", json={"username": "zz"})
    assert (await r.json())["status"] == "invalid"


async def test_avatar_404_without_photos(api: ApiClient, services: Services) -> None:
    await register(services, 2002, username="bob_gift")
    r = await api.login(1001).get("/api/app/recipient/avatar?username=bob_gift")
    assert r.status == 404


async def test_avatar_404_for_unknown_user(api: ApiClient) -> None:
    r = await api.login(1001).get("/api/app/recipient/avatar?username=nobody_here")
    assert r.status == 404
