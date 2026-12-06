"""Registers/refreshes the user, injects translator & admin flag, enforces blocks and maintenance."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, PreCheckoutQuery, TelegramObject

from app.i18n import Translator
from app.services.container import Services


class UserContextMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        tg_user = data.get("event_from_user")
        services: Services | None = data.get("services")
        if tg_user is None or services is None or tg_user.is_bot:
            return await handler(event, data)

        result = await services.users.get_or_create(tg_user)
        if result.is_new or result.changed:
            await services.session.commit()
        user = result.user
        t = Translator(user.language_code)
        is_admin = services.ctx.settings.is_admin(user.user_id)
        data.update(user=user, t=t, is_admin=is_admin, is_new_user=result.is_new)
        request_state = data.get("request_state")
        if request_state is not None:
            request_state.translator = t

        # Payment confirmations are always processed — money already moved.
        if isinstance(event, Message) and (event.successful_payment or event.refunded_payment):
            return await handler(event, data)

        if user.is_blocked and not is_admin:
            await self._deny(event, t("system.blocked"))
            return None
        if not is_admin and await services.config.get("maintenance_mode"):
            await self._deny(event, t("system.maintenance"))
            return None
        return await handler(event, data)

    @staticmethod
    async def _deny(event: TelegramObject, text: str) -> None:
        if isinstance(event, PreCheckoutQuery):
            await event.answer(ok=False, error_message=text[:250])
        elif isinstance(event, CallbackQuery):
            await event.answer(text[:200], show_alert=True)
        elif isinstance(event, Message) and event.chat.type == "private":
            await event.answer(text)
