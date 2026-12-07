"""``/api/app/*`` routes used by the Mini App."""

from __future__ import annotations

from typing import Any

from aiogram.exceptions import TelegramAPIError
from aiohttp import BodyPartReader, web

from app.config import SHOP_CURRENCY, SUPPORTED_LANGUAGES
from app.database.models import OrderStatus, Payment, PaymentMethod, ProductVariant, User
from app.i18n import Translator
from app.logger import get_logger
from app.services.container import AppContext, Services
from app.services.errors import ValidationError
from app.services.order_service import OrderGroup
from app.services.topup_service import topup_status
from app.services.username_service import UsernameService, clean_username
from app.web.keys import CTX_KEY
from app.webapp_api.context import TRANSLATOR_KEY, admit, api_error, api_user, read_json
from app.webapp_api.schemas import category_json, me_json, order_json

routes = web.RouteTableDef()
PREFIX = "/api/app"
AVATAR_MIN_SIZE = 160
PAGE_SIZE = 10
log = get_logger(__name__)


async def _me(services: Services, user: User) -> dict[str, Any]:
    values = await services.config.all()
    methods = [m.value for m in await services.topups.enabled_methods()]
    return me_json(user, services.ctx.settings, values, methods)


@routes.get(f"{PREFIX}/me")
async def get_me(request: web.Request) -> web.Response:
    async with api_user(request) as (_, user, services, _t):
        return web.json_response(await _me(services, user))


@routes.patch(f"{PREFIX}/me")
async def patch_me(request: web.Request) -> web.Response:
    async with api_user(request, write=True) as (_, user, services, _t):
        data = await read_json(request)
        language = data.get("language")
        if language not in SUPPORTED_LANGUAGES:
            raise ValidationError("language")
        await services.users.set_language(user, str(language))
        request[TRANSLATOR_KEY] = Translator(user.language_code)
        return web.json_response(await _me(services, user))


@routes.get(f"{PREFIX}/catalog")
async def get_catalog(request: web.Request) -> web.Response:
    async with api_user(request) as (_, _user, services, t):
        categories = []
        for category in await services.products.list_categories():
            products = await services.products.list_products(category.id)
            categories.append(category_json(category, products, t))
        return web.json_response({"categories": categories}, headers={"Cache-Control": "no-store"})


WALLET_HISTORY = 30


@routes.get(f"{PREFIX}/wallet")
async def get_wallet(request: web.Request) -> web.Response:
    """Balance and the latest wallet entries (internal descriptions are not exposed)."""
    async with api_user(request) as (_, user, services, _t):
        history = await services.wallet.history(user.user_id, limit=WALLET_HISTORY)
        return web.json_response(
            {
                "balance": user.balance,
                "currency": SHOP_CURRENCY,
                "transactions": [
                    {
                        "id": tx.id,
                        "type": tx.type.value,
                        "amount": tx.amount,
                        "delta": tx.wallet_delta,
                        "balance_after": tx.balance_after,
                        "created_at": tx.created_at.isoformat(),
                    }
                    for tx in history
                ],
            },
            headers={"Cache-Control": "no-store"},
        )


@routes.post(f"{PREFIX}/recipient/check")
async def check_recipient(request: web.Request) -> web.Response:
    async with api_user(request, write=True) as (_, _user, services, _t):
        data = await read_json(request)
        result = await UsernameService(services.session).check(str(data.get("username") or ""))
        return web.json_response(
            {
                "status": result.status.value,
                "username": result.username,
                "display_name": result.display_name,
                "has_avatar": result.user_id is not None,
            }
        )


@routes.get(f"{PREFIX}/recipient/avatar")
async def recipient_avatar(request: web.Request) -> web.Response:
    """Profile photo of a known recipient, proxied so the bot token never reaches the browser."""
    async with api_user(request) as (_, _user, services, _t):
        username = clean_username(request.query.get("username", ""))
        found = await UsernameService(services.session).find_user(username) if username else None
        if found is None:
            raise api_error(404, "not_found")
        bot = services.ctx.bot
        try:
            photos = await bot.get_user_profile_photos(found.user_id, limit=1)
            if not photos.photos:
                raise api_error(404, "not_found")
            sizes = sorted(photos.photos[0], key=lambda p: p.width)
            size = next((p for p in sizes if p.width >= AVATAR_MIN_SIZE), sizes[-1])
            buffer = await bot.download(size.file_id, seek=True)
        except TelegramAPIError:
            raise api_error(404, "not_found") from None
        if buffer is None:
            raise api_error(404, "not_found")
        return web.Response(
            body=buffer.read(),
            content_type="image/jpeg",
            headers={"Cache-Control": "private, max-age=3600"},
        )


def _int_field(data: dict[str, Any], key: str) -> int:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValidationError(key)
    return value


def _opt_str(data: dict[str, Any], key: str, limit: int = 64) -> str | None:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > limit:
        raise ValidationError(key)
    return value.strip() or None


@routes.post(f"{PREFIX}/quote")
async def post_quote(request: web.Request) -> web.Response:
    async with api_user(request) as (_, user, services, t):
        data = await read_json(request)
        quote = await services.purchase.quote(
            user.user_id, _int_field(data, "variant_id"), _opt_str(data, "promo_code", 32)
        )
        return web.json_response(
            {
                "subtotal": quote.subtotal,
                "discount": quote.discount,
                "total": quote.total,
                "promo": {
                    "ok": quote.promo_ok,
                    "error_code": quote.promo_error.removeprefix("error.") if quote.promo_error else None,
                    "message": t(quote.promo_error) if quote.promo_error else None,
                },
            }
        )


@routes.post(f"{PREFIX}/orders")
async def post_order(request: web.Request) -> web.Response:
    async with api_user(request, write=True) as (_, user, services, _t):
        data = await read_json(request)
        key = _opt_str(data, "idempotency_key")
        if key is None:
            raise ValidationError("idempotency_key")
        services.purchase.sales_enabled = bool(await services.config.get("sales_enabled"))
        order = await services.purchase.buy(
            user.user_id,
            _int_field(data, "variant_id"),
            recipient_username=_opt_str(data, "recipient_username", 128),
            promo_code=_opt_str(data, "promo_code", 32),
            idempotency_key=key,
        )
        body = order_json(order)
        if order.status is OrderStatus.PAID:
            auto = bool(await services.config.get("auto_fulfillment"))
            services.ctx.spawn(_deliver(services.ctx, order.id, user.user_id, auto))
        return web.json_response(body)


async def _deliver(ctx: AppContext, order_id: int, user_id: int, auto_enabled: bool) -> None:
    """Run delivery after the HTTP response, in its own session."""
    try:
        async with ctx.session_factory() as session:
            services = Services(session, ctx)
            order = await services.orders.orders.get(order_id)
            user = await services.users.repo.get(user_id)
            if order is not None and user is not None:
                await services.checkout.after_order_paid(order, user, auto_enabled=auto_enabled)
    except Exception:
        log.exception("webapp.delivery_failed", order_id=order_id)


@routes.get(f"{PREFIX}/orders")
async def list_orders(request: web.Request) -> web.Response:
    async with api_user(request) as (_, user, services, _t):
        try:
            group = OrderGroup(request.query.get("group", "active"))
            page = max(0, int(request.query.get("page", "0")))
        except ValueError:
            raise ValidationError("query") from None
        orders = await services.orders.list_user_orders(user.user_id, group, page=page, page_size=PAGE_SIZE)
        return web.json_response(
            {"orders": [order_json(o) for o in orders[:PAGE_SIZE]], "has_more": len(orders) > PAGE_SIZE}
        )


@routes.get(f"{PREFIX}/orders/{{public_id}}")
async def get_order(request: web.Request) -> web.Response:
    async with api_user(request) as (_, user, services, _t):
        order = await services.orders.get_user_order(request.match_info["public_id"][:16], user.user_id)
        return web.json_response(order_json(order))


MAX_RECEIPT_BYTES = 10 * 1024 * 1024


def _image_kind(head: bytes) -> str | None:
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


async def _topup_json(services: Services, payment: Payment) -> dict[str, Any]:
    instructions = await services.topups.instructions(payment)
    return {
        "id": payment.public_id,
        "amount": payment.amount,
        "method": payment.method.value,
        "status": topup_status(payment),
        "expires_at": payment.expires_at.isoformat() if payment.expires_at else None,
        "cancel_reason": payment.cancel_reason,
        "instructions": instructions.as_dict() if instructions else None,
    }


@routes.post(f"{PREFIX}/topups")
async def post_topup(request: web.Request) -> web.Response:
    async with api_user(request, write=True) as (_, user, services, _t):
        data = await read_json(request)
        try:
            method = PaymentMethod(str(data.get("method")))
        except ValueError:
            raise ValidationError("method", i18n_key="error.topup_method") from None
        amount = _int_field(data, "amount")
        payment, _ = await services.topups.create(user.user_id, amount, method)
        return web.json_response(await _topup_json(services, payment))


@routes.get(f"{PREFIX}/topups/{{public_id}}")
async def get_topup(request: web.Request) -> web.Response:
    async with api_user(request) as (_, user, services, _t):
        payment = await services.topups.get_for_user(request.match_info["public_id"][:24], user.user_id)
        return web.json_response(await _topup_json(services, payment))


@routes.post(f"{PREFIX}/topups/{{public_id}}/cancel")
async def cancel_topup(request: web.Request) -> web.Response:
    async with api_user(request, write=True) as (_, user, services, _t):
        payment = await services.topups.cancel_by_user(request.match_info["public_id"][:24], user.user_id)
        return web.json_response(await _topup_json(services, payment))


@routes.post(f"{PREFIX}/topups/{{public_id}}/receipt")
async def upload_receipt(request: web.Request) -> web.Response:
    # Read the whole upload before opening a DB session: a slow client must not hold a connection.
    init = admit(request, write=True)
    t = Translator(init.user.language_code or request.app[CTX_KEY].settings.default_language)
    image, kind = await _read_receipt(request, t)
    async with api_user(request, write=True, init=init) as (_, user, services, _t):
        payment = await services.topups.submit_receipt(
            request.match_info["public_id"][:24], user.user_id, image, f"receipt.{kind}"
        )
        return web.json_response(await _topup_json(services, payment))


async def _read_receipt(request: web.Request, t: Translator) -> tuple[bytes, str]:
    if request.content_length is not None and request.content_length > MAX_RECEIPT_BYTES + 64 * 1024:
        raise api_error(413, "too_large", t("error.receipt_too_large"))
    try:
        reader = await request.multipart()
    except (AssertionError, ValueError):
        raise ValidationError("multipart") from None
    image = bytearray()
    while True:
        part = await reader.next()
        if part is None:
            break
        if not isinstance(part, BodyPartReader) or part.name != "file":
            continue
        while chunk := await part.read_chunk(64 * 1024):
            image.extend(chunk)
            if len(image) > MAX_RECEIPT_BYTES:
                raise api_error(413, "too_large", t("error.receipt_too_large"))
        break
    kind = _image_kind(bytes(image[:16]))
    if kind is None:
        raise api_error(415, "not_image", t("error.receipt_not_image"))
    return bytes(image), kind


# Telegram gift pictures by file_id; few dozen small .webp files, so kept in memory for the process.
GIFT_IMAGES: web.AppKey[dict[str, tuple[bytes, str]]] = web.AppKey("gift_images", dict)
GIFT_IMAGE_CACHE_LIMIT = 256


@routes.get(PREFIX + "/gifts/{variant_id:\\d+}/image")
async def gift_image(request: web.Request) -> web.Response:
    """Picture of a Telegram gift on sale, proxied so the bot token never reaches the browser.

    Public like any product image: it shows only Telegram's own gift artwork.
    """
    ctx = request.app[CTX_KEY]
    async with ctx.session_factory() as session:
        variant = await session.get(ProductVariant, int(request.match_info["variant_id"]))
        file_id = (
            (variant.fulfillment_data or {}).get("thumb_file_id") if variant and variant.is_active else None
        )
    if not file_id:
        raise api_error(404, "not_found")
    cache = request.app[GIFT_IMAGES]
    if file_id not in cache:
        try:
            file = await ctx.bot.get_file(file_id)
            buffer = await ctx.bot.download_file(file.file_path or "", seek=True)
        except TelegramAPIError:
            raise api_error(404, "not_found") from None
        if buffer is None:
            raise api_error(404, "not_found")
        content_type = "image/jpeg" if (file.file_path or "").endswith((".jpg", ".jpeg")) else "image/webp"
        if len(cache) >= GIFT_IMAGE_CACHE_LIMIT:
            cache.clear()
        cache[file_id] = (buffer.read(), content_type)
    body, content_type = cache[file_id]
    return web.Response(
        body=body, content_type=content_type, headers={"Cache-Control": "public, max-age=86400"}
    )


def setup_webapp_api(app: web.Application) -> None:
    app[GIFT_IMAGES] = {}
    app.router.add_routes(routes)
