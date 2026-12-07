"""``/api/app/*`` routes used by the Mini App."""

from __future__ import annotations

from aiogram.exceptions import TelegramAPIError
from aiohttp import web

from app.config import SUPPORTED_LANGUAGES
from app.i18n import Translator
from app.services.errors import ValidationError
from app.services.username_service import UsernameService, clean_username
from app.webapp_api.context import TRANSLATOR_KEY, api_error, api_user, read_json
from app.webapp_api.schemas import category_json, me_json

routes = web.RouteTableDef()
PREFIX = "/api/app"
AVATAR_MIN_SIZE = 160


@routes.get(f"{PREFIX}/me")
async def get_me(request: web.Request) -> web.Response:
    async with api_user(request) as (_, user, services, _t):
        values = await services.config.all()
        return web.json_response(me_json(user, services.ctx.settings, values))


@routes.patch(f"{PREFIX}/me")
async def patch_me(request: web.Request) -> web.Response:
    async with api_user(request, write=True) as (_, user, services, _t):
        data = await read_json(request)
        language = data.get("language")
        if language not in SUPPORTED_LANGUAGES:
            raise ValidationError("language")
        await services.users.set_language(user, str(language))
        request[TRANSLATOR_KEY] = Translator(user.language_code)
        values = await services.config.all()
        return web.json_response(me_json(user, services.ctx.settings, values))


@routes.get(f"{PREFIX}/catalog")
async def get_catalog(request: web.Request) -> web.Response:
    async with api_user(request) as (_, _user, services, _t):
        categories = []
        for category in await services.products.list_categories():
            products = await services.products.list_products(category.id)
            categories.append(category_json(category, products))
        return web.json_response({"categories": categories}, headers={"Cache-Control": "no-store"})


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


def setup_webapp_api(app: web.Application) -> None:
    app.router.add_routes(routes)
