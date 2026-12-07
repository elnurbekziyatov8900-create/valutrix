"""The Mini App is served by the bot's own web server under /app/."""

from __future__ import annotations

import dataclasses
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from app.config import Settings
from app.services.container import AppContext
from tests.conftest import ApiClient

INDEX = "<!doctype html><title>PREMORA</title><div id=root></div>"


async def _client(ctx: AppContext, settings: Settings, dist: Path) -> AsyncIterator[ApiClient]:
    from aiohttp.test_utils import TestClient, TestServer

    from app.web.server import build_web_app

    patched = dataclasses.replace(ctx, settings=settings.model_copy(update={"webapp_dist_dir": str(dist)}))
    async with TestClient(TestServer(build_web_app(patched))) as client:
        yield ApiClient(client)


@pytest.fixture
async def api_with_dist(ctx: AppContext, settings: Settings, tmp_path: Path) -> AsyncIterator[ApiClient]:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX, encoding="utf-8")
    (dist / "assets" / "index-abc123.js").write_text("console.log('premora')", encoding="utf-8")
    async for client in _client(ctx, settings, dist):
        yield client


@pytest.fixture
async def api_without_dist(ctx: AppContext, settings: Settings, tmp_path: Path) -> AsyncIterator[ApiClient]:
    async for client in _client(ctx, settings, tmp_path / "missing"):
        yield client


def _assert_spa_headers(resp) -> None:  # type: ignore[no-untyped-def]
    csp = resp.headers.get("Content-Security-Policy", "")
    assert "default-src 'self'" in csp
    assert "script-src 'self' https://telegram.org" in csp
    assert "frame-ancestors https://web.telegram.org https://*.telegram.org" in csp
    assert "X-Frame-Options" not in resp.headers  # Telegram Web embeds the app in an iframe
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"


async def test_spa_index_and_fallback(api_with_dist: ApiClient) -> None:
    for path in ("/app/", "/app/wallet", "/app/orders/PRM-ABC123"):
        resp = await api_with_dist.get(path)
        assert resp.status == 200, path
        assert resp.content_type == "text/html"
        assert resp.headers["Cache-Control"] == "no-cache"
        assert await resp.text() == INDEX
        _assert_spa_headers(resp)

    redirect = await api_with_dist.get("/app", allow_redirects=False)
    assert redirect.status == 301
    assert redirect.headers["Location"] == "/app/"


async def test_spa_assets_immutable(api_with_dist: ApiClient) -> None:
    resp = await api_with_dist.get("/app/assets/index-abc123.js")
    assert resp.status == 200
    assert resp.headers["Cache-Control"] == "public, max-age=31536000, immutable"
    assert await resp.text() == "console.log('premora')"
    _assert_spa_headers(resp)

    missing = await api_with_dist.get("/app/assets/nope.js")
    assert missing.status == 404
    # a dotted path outside /assets is not the SPA fallback either
    assert (await api_with_dist.get("/app/robots.txt")).status == 404
    # no escaping the dist directory
    assert (await api_with_dist.get("/app/assets/../../secret.txt")).status in {403, 404}


async def test_spa_missing_dist_503(api_without_dist: ApiClient) -> None:
    resp = await api_without_dist.get("/app/")
    assert resp.status == 503
    assert "Mini App is not built" in await resp.text()
    # the rest of the server keeps working
    assert (await api_without_dist.get("/health")).status == 200


async def test_api_still_has_x_frame_options(api: ApiClient) -> None:
    resp = await api.login().get("/api/app/me")
    assert resp.status == 200
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert "Content-Security-Policy" not in resp.headers
    health = await api.get("/health")
    assert health.headers.get("X-Frame-Options") == "DENY"
