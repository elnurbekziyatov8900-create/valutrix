from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import TelegramObject

from app.config import Settings


class AdminFilter(BaseFilter):
    """Passes only for Telegram user ids listed in ADMIN_USER_IDS (checked on every update)."""

    async def __call__(self, event: TelegramObject, settings: Settings | None = None) -> bool:
        user = getattr(event, "from_user", None)
        return bool(user and settings and settings.is_admin(user.id))
