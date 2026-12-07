"""Telegram Mini App initData validation."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from urllib.parse import parse_qsl, urlencode

import pytest

from app.webapp_api.auth import InitDataError, validate_init_data
from tests.conftest import init_data_for

TOKEN = "123456:TEST-TOKEN"


def test_accepts_valid() -> None:
    data = validate_init_data(init_data_for(1001, start_param="birthday"), TOKEN)
    assert data.user.id == 1001
    assert data.user.username == "alice"
    assert data.start_param == "birthday"
    assert data.auth_date.tzinfo is not None


def test_rejects_tampered_field() -> None:
    pairs = dict(parse_qsl(init_data_for(1001)))
    pairs["user"] = pairs["user"].replace("1001", "1002")
    with pytest.raises(InitDataError):
        validate_init_data(urlencode(pairs), TOKEN)


def test_rejects_foreign_bot_signature() -> None:
    with pytest.raises(InitDataError):
        validate_init_data(init_data_for(1001, bot_token="999:OTHER"), TOKEN)


def test_rejects_stale_auth_date() -> None:
    raw = init_data_for(1001, auth_date=int(time.time()) - 86_401)
    with pytest.raises(InitDataError):
        validate_init_data(raw, TOKEN)


def test_rejects_future_auth_date() -> None:
    raw = init_data_for(1001, auth_date=int(time.time()) + 600)
    with pytest.raises(InitDataError):
        validate_init_data(raw, TOKEN)


def test_rejects_missing_hash() -> None:
    pairs = dict(parse_qsl(init_data_for(1001)))
    pairs.pop("hash")
    with pytest.raises(InitDataError):
        validate_init_data(urlencode(pairs), TOKEN)


def test_rejects_garbage() -> None:
    with pytest.raises(InitDataError):
        validate_init_data("", TOKEN)
    with pytest.raises(InitDataError):
        validate_init_data("hash=abc&user=%7Bbad", TOKEN)


def test_now_override() -> None:
    raw = init_data_for(1001, auth_date=1_700_000_000)
    now = datetime.fromtimestamp(1_700_000_100, UTC)
    assert validate_init_data(raw, TOKEN, now=now).user.id == 1001
