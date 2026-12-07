from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from app.services.container import AppContext, RequestState, Services


class DatabaseMiddleware(BaseMiddleware):
    """One AsyncSession per update. Uncommitted work is rolled back when the handler fails."""

    def __init__(self, ctx: AppContext) -> None:
        self.ctx = ctx

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with self.ctx.session_factory() as session:
            data["session"] = session
            data["services"] = Services(session, self.ctx)
            data["ctx"] = self.ctx
            data["settings"] = self.ctx.settings
            data["request_state"] = RequestState()
            try:
                return await handler(event, data)
            except Exception:
                await session.rollback()
                raise
