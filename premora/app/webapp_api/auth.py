"""Validation of Telegram Mini App ``initData``.

https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import parse_qsl

from aiogram.types import User
from pydantic import ValidationError

FUTURE_SKEW_SECONDS = 60


class InitDataError(Exception):
    """initData is missing, forged, or too old."""


@dataclass(frozen=True, slots=True)
class InitData:
    user: User
    auth_date: datetime
    start_param: str | None
    query_id: str | None


def validate_init_data(
    raw: str, bot_token: str, *, max_age: int = 86_400, now: datetime | None = None
) -> InitData:
    try:
        pairs = dict(parse_qsl(raw, keep_blank_values=True, strict_parsing=True))
    except ValueError as exc:
        raise InitDataError("malformed") from exc
    received = pairs.pop("hash", "")
    if not received:
        raise InitDataError("missing hash")
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received):
        raise InitDataError("bad hash")

    try:
        auth_date = datetime.fromtimestamp(int(pairs["auth_date"]), UTC)
        user_data = json.loads(pairs["user"])
        user_data.setdefault("is_bot", False)  # Mini App user objects omit it
        user = User.model_validate(user_data)
    except (KeyError, ValueError, TypeError, AttributeError, ValidationError) as exc:
        raise InitDataError("bad payload") from exc
    age = ((now or datetime.now(UTC)) - auth_date).total_seconds()
    if age > max_age or age < -FUTURE_SKEW_SECONDS:
        raise InitDataError("expired")
    return InitData(
        user=user,
        auth_date=auth_date,
        start_param=pairs.get("start_param") or None,
        query_id=pairs.get("query_id") or None,
    )
