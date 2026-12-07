"""aiohttp application: health checks, partner promo API and (optionally) the Telegram webhook.

Partner API (for the owner's other bots)
----------------------------------------
GET /api/v1/promo?lang=uz        header ``X-Premora-Key: <source api key>``
    -> {"text", "parse_mode", "photo_url", "button": {"text","url"}, "deep_link", "advertisement_id"}
GET /api/v1/link?campaign=xmas   header ``X-Premora-Key``
    -> {"deep_link"}
"""

from __future__ import annotations

from aiohttp import web
from sqlalchemy import text

from app.config import SUPPORTED_LANGUAGES
from app.logger import get_logger
from app.payments.click import ClickProvider, click_complete, click_prepare
from app.payments.payme import payme_webhook
from app.services.container import AppContext, Services
from app.utils.text import is_valid_code
from app.web.keys import API_READ_LIMITER, API_WRITE_LIMITER, CTX_KEY, LIMITER_KEY, RateLimiter
from app.web.spa import CSP, is_spa_path, setup_spa
from app.webapp_api.context import domain_errors
from app.webapp_api.routes import setup_webapp_api

log = get_logger(__name__)


async def health(request: web.Request) -> web.Response:
    """Liveness: the process is up."""
    return web.json_response({"status": "ok"})


async def ready(request: web.Request) -> web.Response:
    """Readiness: database (and Redis when configured) reachable."""
    ctx = request.app[CTX_KEY]
    checks: dict[str, str] = {}
    try:
        async with ctx.session_factory() as session:
            await session.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        log.warning("ready.database_failed", error=str(exc))
        checks["database"] = "error"
    if ctx.redis is not None:
        try:
            await ctx.redis.ping()
            checks["redis"] = "ok"
        except Exception as exc:
            log.warning("ready.redis_failed", error=str(exc))
            checks["redis"] = "error"
    healthy = all(v == "ok" for v in checks.values())
    return web.json_response(
        {"status": "ok" if healthy else "degraded", **checks}, status=200 if healthy else 503
    )


def _client_key(request: web.Request) -> str:
    return request.headers.get("X-Premora-Key", "")[:128]


async def _authenticate(request: web.Request, services: Services):  # type: ignore[no-untyped-def]
    key = _client_key(request)
    limiter = request.app[LIMITER_KEY]
    if not limiter.allow(key or (request.remote or "anon")):
        raise web.HTTPTooManyRequests(text='{"error":"rate_limited"}', content_type="application/json")
    source = await services.referrals.authenticate(key)
    if source is None:
        raise web.HTTPUnauthorized(text='{"error":"invalid_api_key"}', content_type="application/json")
    return source


async def promo(request: web.Request) -> web.Response:
    ctx = request.app[CTX_KEY]
    lang = request.query.get("lang", "en")[:8].lower()
    lang = lang if lang in SUPPORTED_LANGUAGES else "en"
    async with ctx.session_factory() as session:
        services = Services(session, ctx)
        source = await _authenticate(request, services)
        payload = await services.ads.render(source, lang)
    return web.json_response(payload.as_dict(), headers={"Cache-Control": "no-store"})


async def link(request: web.Request) -> web.Response:
    ctx = request.app[CTX_KEY]
    campaign = request.query.get("campaign") or None
    if campaign is not None and not is_valid_code(campaign):
        raise web.HTTPBadRequest(text='{"error":"invalid_campaign"}', content_type="application/json")
    async with ctx.session_factory() as session:
        services = Services(session, ctx)
        source = await _authenticate(request, services)
        if campaign and await services.referrals.repo.get_campaign(source.id, campaign) is None:
            raise web.HTTPNotFound(text='{"error":"unknown_campaign"}', content_type="application/json")
        deep_link = services.referrals.deep_link(source.code, campaign)
    return web.json_response({"deep_link": deep_link})


@web.middleware
async def security_headers(request: web.Request, handler):  # type: ignore[no-untyped-def]
    response = await handler(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    if is_spa_path(request.path):
        # Telegram Web shows the Mini App in an iframe: framing is limited by CSP instead of X-Frame-Options.
        response.headers.setdefault("Content-Security-Policy", CSP)
    else:
        response.headers.setdefault("X-Frame-Options", "DENY")
    return response


def build_web_app(ctx: AppContext) -> web.Application:
    app = web.Application(middlewares=[security_headers, domain_errors], client_max_size=1024 * 1024)
    app[CTX_KEY] = ctx
    app[LIMITER_KEY] = RateLimiter(ctx.settings.partner_api_rate_limit_per_minute)
    app[API_READ_LIMITER] = RateLimiter(60)
    app[API_WRITE_LIMITER] = RateLimiter(10)
    app.router.add_get("/health", health)
    app.router.add_get("/ready", ready)
    if ctx.settings.partner_api_enabled:
        app.router.add_get("/api/v1/promo", promo)
        app.router.add_get("/api/v1/link", link)
    if ctx.settings.payme_merchant_id and ctx.settings.payme_key:
        app.router.add_post("/payments/payme", payme_webhook)
    if ClickProvider(ctx.settings).enabled({}):
        app.router.add_post("/payments/click/prepare", click_prepare)
        app.router.add_post("/payments/click/complete", click_complete)
    setup_webapp_api(app)
    setup_spa(app)
    return app
