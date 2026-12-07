"""aiohttp application keys and the in-process rate limiter shared by all web routes."""

from __future__ import annotations

import time
from collections import defaultdict, deque

from aiohttp import web

from app.services.container import AppContext


class RateLimiter:
    """Sliding-window limiter per key (in-process; enough for one PREMORA instance)."""

    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        window = self.hits[key]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= self.per_minute:
            return False
        window.append(now)
        if len(self.hits) > 10_000:
            self.hits.clear()
        return True


CTX_KEY: web.AppKey[AppContext] = web.AppKey("ctx", AppContext)
LIMITER_KEY: web.AppKey[RateLimiter] = web.AppKey("limiter", RateLimiter)
API_READ_LIMITER: web.AppKey[RateLimiter] = web.AppKey("api_read_limiter", RateLimiter)
API_WRITE_LIMITER: web.AppKey[RateLimiter] = web.AppKey("api_write_limiter", RateLimiter)
