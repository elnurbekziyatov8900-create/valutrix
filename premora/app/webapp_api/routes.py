"""``/api/app/*`` routes used by the Mini App."""

from __future__ import annotations

from aiohttp import web

from app.config import SUPPORTED_LANGUAGES
from app.i18n import Translator
from app.services.errors import ValidationError
from app.webapp_api.context import TRANSLATOR_KEY, api_user, read_json
from app.webapp_api.schemas import category_json, me_json

routes = web.RouteTableDef()
PREFIX = "/api/app"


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


def setup_webapp_api(app: web.Application) -> None:
    app.router.add_routes(routes)
