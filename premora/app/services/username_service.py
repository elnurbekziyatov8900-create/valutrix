"""Gift recipients: normalise a typed @username and look it up among PREMORA users.

The Bot API cannot resolve a private user's username, so a username is "verified" only when that
person has started the bot (we know their user_id and can deliver automatically). Any other valid
username is "unverified": the purchase is allowed, delivery is manual.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import User

_USERNAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{3,31}$")
_LINK_RE = re.compile(r"^(?:https?://)?(?:www\.)?(?:t|telegram)\.me/", re.IGNORECASE)


class RecipientStatus(StrEnum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    INVALID = "invalid"


@dataclass(slots=True)
class RecipientCheck:
    status: RecipientStatus
    username: str | None = None
    user_id: int | None = None
    display_name: str | None = None


def clean_username(raw: str) -> str | None:
    value = _LINK_RE.sub("", raw.strip()).removeprefix("@").strip("/")
    return value if _USERNAME_RE.match(value) else None


class UsernameService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def find_user(self, username: str) -> User | None:
        stmt = (
            select(User)
            .where(func.lower(User.username) == username.lower())
            .order_by(User.last_seen_at.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def check(self, raw: str) -> RecipientCheck:
        username = clean_username(raw)
        if username is None:
            return RecipientCheck(RecipientStatus.INVALID)
        user = await self.find_user(username)
        if user is None:
            return RecipientCheck(RecipientStatus.UNVERIFIED, username=username)
        return RecipientCheck(
            RecipientStatus.VERIFIED,
            username=user.username or username,
            user_id=user.user_id,
            display_name=user.first_name or user.username,
        )
