from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from aiogram.types import User as TgUser
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import SUPPORTED_LANGUAGES
from app.database.models import User, utcnow
from app.database.repositories import UserRepository
from app.services.audit_service import AuditService
from app.services.errors import NotFoundError

LAST_SEEN_RESOLUTION = timedelta(minutes=5)


def pick_language(language_code: str | None, default: str = "en") -> str:
    code = (language_code or "").split("-")[0].lower()
    return code if code in SUPPORTED_LANGUAGES else default


@dataclass(slots=True)
class RegistrationResult:
    user: User
    is_new: bool
    changed: bool = False


class UserService:
    def __init__(self, session: AsyncSession, default_language: str = "en") -> None:
        self.session = session
        self.repo = UserRepository(session)
        self.default_language = default_language

    async def get_or_create(self, tg_user: TgUser) -> RegistrationResult:
        """Race-safe upsert: concurrent /start updates cannot create duplicates."""
        existing = await self.repo.get(tg_user.id)
        if existing is not None:
            return RegistrationResult(user=existing, is_new=False, changed=self.touch(existing, tg_user))
        now = utcnow()
        stmt = (
            insert(User)
            .values(
                user_id=tg_user.id,
                username=tg_user.username,
                first_name=(tg_user.first_name or "")[:128],
                last_name=(tg_user.last_name or None) and tg_user.last_name[:128],
                language_code=pick_language(tg_user.language_code, self.default_language),
                first_seen_at=now,
                last_seen_at=now,
                created_at=now,
                updated_at=now,
            )
            .on_conflict_do_nothing(index_elements=[User.user_id])
            .returning(User.user_id)
        )
        inserted = (await self.session.execute(stmt)).scalar_one_or_none()
        user = await self.repo.get(tg_user.id)
        assert user is not None
        return RegistrationResult(user=user, is_new=inserted is not None, changed=True)

    def touch(self, user: User, tg_user: TgUser) -> bool:
        """Refresh profile fields; returns True when something changed (caller commits)."""
        changed = False
        now = utcnow()
        if user.username != tg_user.username:
            user.username = tg_user.username
            changed = True
        first_name = (tg_user.first_name or "")[:128]
        if user.first_name != first_name:
            user.first_name = first_name
            changed = True
        if user.has_blocked_bot:
            user.has_blocked_bot = False
            changed = True
        if now - user.last_seen_at > LAST_SEEN_RESOLUTION:
            user.last_seen_at = now
            changed = True
        return changed

    async def get(self, user_id: int) -> User:
        user = await self.repo.get(user_id)
        if user is None:
            raise NotFoundError("user")
        return user

    async def set_language(self, user: User, language: str) -> None:
        if language not in SUPPORTED_LANGUAGES:
            return
        user.language_code = language
        await self.session.commit()

    async def search(self, query: str) -> list[User]:
        return await self.repo.search(query)

    async def set_blocked(self, user_id: int, blocked: bool, *, actor_id: int) -> User:
        user = await self.get(user_id)
        user.is_blocked = blocked
        AuditService(self.session).record(
            "user.block" if blocked else "user.unblock",
            actor_id=actor_id,
            entity_type="user",
            entity_id=user_id,
        )
        await self.session.commit()
        return user
