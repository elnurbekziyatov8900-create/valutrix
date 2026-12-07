"""Serves the built Mini App (``webapp/dist``) under ``/app/``.

* ``/app/assets/*`` are content-hashed by Vite: cached for a year.
* Any other ``/app/...`` path without a file extension is a client-side route: ``index.html``
  (never cached, so a deploy is picked up on the next open).
* If the frontend was not built, ``/app/`` answers 503 and the bot keeps running.
"""

from __future__ import annotations

from pathlib import Path

from aiohttp import web

from app.web.keys import CTX_KEY

PREFIX = "/app"
ASSET_CACHE = "public, max-age=31536000, immutable"
CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self' https://telegram.org",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob:",
        "connect-src 'self'",
        "font-src 'self'",
        "frame-ancestors https://web.telegram.org https://*.telegram.org",
    ]
)


def is_spa_path(path: str) -> bool:
    return path == PREFIX or path.startswith(PREFIX + "/")


def _dist(request: web.Request) -> Path:
    return Path(request.app[CTX_KEY].settings.webapp_dist_dir).resolve()


async def _redirect(request: web.Request) -> web.Response:
    raise web.HTTPMovedPermanently(PREFIX + "/")


async def _serve(request: web.Request) -> web.StreamResponse:
    dist = _dist(request)
    index = dist / "index.html"
    if not index.is_file():
        return web.Response(status=503, text="Mini App is not built", headers={"Cache-Control": "no-store"})

    tail = request.match_info.get("tail", "")
    if tail.startswith("assets/"):
        assets = (dist / "assets").resolve()
        target = (dist / tail).resolve()
        if target.is_relative_to(assets) and target.is_file():
            return web.FileResponse(target, headers={"Cache-Control": ASSET_CACHE})
        return web.Response(status=404, text="Not found")
    if "." in tail.rsplit("/", 1)[-1]:
        return web.Response(status=404, text="Not found")
    return web.FileResponse(index, headers={"Cache-Control": "no-cache", "Content-Type": "text/html"})


def setup_spa(app: web.Application) -> None:
    app.router.add_get(PREFIX, _redirect)
    app.router.add_get(PREFIX + "/{tail:.*}", _serve)
