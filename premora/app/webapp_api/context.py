"""Per-request plumbing for the Mini App API: auth, user, services, translator, errors."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

from aiohttp import web

from app.database.models import User
from app.i18n import Translator
from app.logger import get_logger
from app.services.container import AppContext, Services
from app.services.errors import InsufficientBalanceError, NotFoundError, PremoraError
from app.web.keys import API_READ_LIMITER, API_WRITE_LIMITER, CTX_KEY
from app.webapp_api.auth import InitData, InitDataError, validate_init_data

log = get_logger(__name__)
TRANSLATOR_KEY: web.RequestKey[Translator] = web.RequestKey("premora_t", Translator)
MAX_JSON_BYTES = 64 * 1024


class ApiError(web.HTTPError):
    """An HTTP error carrying the Mini App error envelope, for any status code."""

    def __init__(self, status: int, body: str) -> None:
        self.status_code = status
        super().__init__(text=body, content_type="application/json")


def api_error(status: int, code: str, message: str = "", **extra: Any) -> web.HTTPException:
    body = json.dumps({"error": {"code": code, "message": message or code, **extra}})
    return ApiError(status, body)


def _translator(request: web.Request) -> Translator:
    t: Translator | None = request.get(TRANSLATOR_KEY)
    if t is not None:
        return t
    return Translator(request.app[CTX_KEY].settings.default_language)


@web.middleware
async def domain_errors(
    request: web.Request, handler: Callable[[web.Request], Awaitable[web.StreamResponse]]
) -> web.StreamResponse:
    """Turn service-layer errors into the API error envelope, in the user's language."""
    try:
        return await handler(request)
    except PremoraError as exc:
        if not request.path.startswith("/api/app/"):
            raise
        t = _translator(request)
        code = exc.i18n_key.removeprefix("error.")
        params = dict(exc.params)
        extra: dict[str, Any] = {}
        if isinstance(exc, InsufficientBalanceError):
            balance, amount = int(params.get("balance", 0)), int(params.get("amount", 0))
            extra["need"] = max(0, amount - balance)
            params = {"balance": balance, "amount": amount, "need": extra["need"]}
        status = 404 if isinstance(exc, NotFoundError) else 402 if extra else 400
        raise api_error(status, code, t(exc.i18n_key, **_money_params(params)), **extra) from None


def _money_params(params: dict[str, Any]) -> dict[str, Any]:
    from app.utils.text import money

    keys = {"balance", "amount", "need", "min", "max"}
    return {k: money(v) if isinstance(v, int) and k in keys else v for k, v in params.items()}


async def read_json(request: web.Request) -> dict[str, Any]:
    if request.content_length is not None and request.content_length > MAX_JSON_BYTES:
        raise api_error(413, "too_large")
    try:
        data = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        data = None
    if not isinstance(data, dict):
        raise api_error(400, "validation", _translator(request)("error.validation"))
    return data


def authenticate(request: web.Request) -> InitData:
    ctx = request.app[CTX_KEY]
    header = request.headers.get("Authorization", "")
    scheme, _, raw = header.partition(" ")
    if scheme.lower() != "tma" or not raw:
        raise api_error(401, "unauthorized")
    try:
        return validate_init_data(
            raw.strip(),
            ctx.settings.bot_token.get_secret_value(),
            max_age=ctx.settings.init_data_max_age_seconds,
        )
    except InitDataError as exc:
        log.info("webapp.auth_rejected", reason=str(exc))
        raise api_error(401, "unauthorized") from None


def admit(request: web.Request, *, write: bool = False) -> InitData:
    """Authenticate and rate-limit a request without touching the database."""
    init = authenticate(request)
    limiter = request.app[API_WRITE_LIMITER if write else API_READ_LIMITER]
    if not limiter.allow(f"u{init.user.id}"):
        raise api_error(429, "rate_limited")
    return init


@asynccontextmanager
async def api_user(
    request: web.Request, *, write: bool = False, init: InitData | None = None
) -> AsyncIterator[tuple[InitData, User, Services, Translator]]:
    """Authenticate the Mini App user and open a DB session bound to the request.

    Pass ``init`` from an earlier :func:`admit` call to skip authenticating twice.
    """
    ctx: AppContext = request.app[CTX_KEY]
    if init is None:
        init = admit(request, write=write)
    async with ctx.session_factory() as session:
        services = Services(session, ctx)
        result = await services.users.get_or_create(init.user)
        user = result.user
        if result.is_new and init.start_param:
            await services.referrals.attribute(user, is_new=True, payload=init.start_param)
        if result.is_new or result.changed:
            await session.commit()
        t = Translator(user.language_code)
        request[TRANSLATOR_KEY] = t
        is_admin = ctx.settings.is_admin(user.user_id)
        if user.is_blocked and not is_admin:
            raise api_error(403, "banned", t("system.blocked"))
        if not is_admin and await services.config.get("maintenance_mode"):
            raise api_error(503, "maintenance", t("system.maintenance"))
        yield init, user, services, t
