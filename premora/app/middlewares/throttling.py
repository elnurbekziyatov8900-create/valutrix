"""Per-user flood protection. Payment service messages are never throttled."""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.logger import get_logger

log = get_logger(__name__)


class ThrottlingMiddleware(BaseMiddleware):
    def __init__(
        self, *, limit: int, window: int, redis: Redis | None = None, exempt_ids: set[int] | None = None
    ) -> None:
        self.limit = limit
        self.window = window
        self.redis = redis
        self.exempt = exempt_ids or set()
        self._memory: dict[int, tuple[float, int]] = {}

    async def _hit(self, user_id: int) -> int:
        if self.redis is not None:
            key = f"premora:throttle:{user_id}:{int(time.time()) // self.window}"
            try:
                async with self.redis.pipeline(transaction=True) as pipe:
                    pipe.incr(key)
                    pipe.expire(key, self.window + 1)
                    count, _ = await pipe.execute()
                return int(count)
            except RedisError as exc:  # degrade gracefully to in-memory limiting
                log.warning("throttle.redis_error", error=str(exc))
        now = time.monotonic()
        started, count = self._memory.get(user_id, (now, 0))
        if now - started >= self.window:
            started, count = now, 0
        count += 1
        self._memory[user_id] = (started, count)
        if len(self._memory) > 50_000:
            self._memory.clear()
        return count

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, Message) and (event.successful_payment or event.refunded_payment):
            return await handler(event, data)
        user = getattr(event, "from_user", None)
        if user is None or user.id in self.exempt:
            return await handler(event, data)
        count = await self._hit(user.id)
        if count > self.limit:
            if count == self.limit + 1 and isinstance(event, CallbackQuery):
                await event.answer("⏳", show_alert=False)
            log.info("throttle.dropped", user_id=user.id, count=count)
            return None
        return await handler(event, data)
