"""Test fixtures. Tests run against a real PostgreSQL database (row locks, ON CONFLICT, JSONB).

Set TEST_DATABASE_URL, e.g. postgresql+asyncpg://premora:premora@localhost:5432/premora_test
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest
from aiogram import Bot, Dispatcher, Router
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import (
    GetAvailableGifts,
    GetFile,
    GetMyStarBalance,
    GetUserProfilePhotos,
    SendMessage,
    SendPhoto,
    TelegramMethod,
)
from aiogram.types import Chat, File, Gifts, Message, PhotoSize, StarAmount, UserProfilePhotos
from aiogram.types import User as TgUser
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.bootstrap import ensure_reference_data
from app.config import Settings, normalize_database_url
from app.database.models import Base, DeliveryMethod, Product, ProductVariant
from app.database.session import create_session_factory
from app.fulfillment import FulfillmentRegistry
from app.services.container import AppContext, Services
from app.services.notification_service import NotificationService
from app.services.product_service import ProductService
from app.services.settings_service import SettingsCache

TEST_DATABASE_URL = normalize_database_url(
    os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://premora:premora@localhost:5432/premora_test")
)
ADMIN_ID = 900_000_001


# --- fakes ------------------------------------------------------------------------------
@dataclass
class FakeGateway:
    """Stands in for Telegram's payments API (refunds of legacy Stars payments)."""

    refunds: list[dict[str, Any]] = field(default_factory=list)
    fail_refund: bool = False

    async def refund(self, *, user_id: int, telegram_payment_charge_id: str) -> None:
        if self.fail_refund:
            raise RuntimeError("telegram refund failed")
        self.refunds.append({"user_id": user_id, "charge_id": telegram_payment_charge_id})


class RecordingSession(BaseSession):
    """aiogram HTTP session that never touches the network and records every Bot API call."""

    def __init__(self) -> None:
        super().__init__()
        self.requests: list[TelegramMethod[Any]] = []
        self.star_balance = 0  # what getMyStarBalance reports
        self.available_gifts = Gifts(gifts=[])  # what getAvailableGifts reports
        self.files: dict[str, bytes] = {}  # file_id -> content served by getFile + download

    async def make_request(self, bot: Bot, method: TelegramMethod[Any], timeout: int | None = None) -> Any:
        self.requests.append(method)
        if isinstance(method, GetMyStarBalance):
            return StarAmount(amount=self.star_balance)
        if isinstance(method, GetAvailableGifts):
            return self.available_gifts
        if isinstance(method, GetFile):
            if method.file_id not in self.files:
                raise TelegramBadRequest(method, "Bad Request: invalid file_id")
            return File(
                file_id=method.file_id,
                file_unique_id=f"u{method.file_id}",
                file_path=f"thumbnails/{method.file_id}.webp",
            )
        if isinstance(method, GetUserProfilePhotos):
            return UserProfilePhotos(total_count=0, photos=[])
        if isinstance(method, SendPhoto):
            file_id = method.photo if isinstance(method.photo, str) else f"photo-{len(self.requests)}"
            return Message(
                message_id=len(self.requests),
                date=datetime.now(UTC),
                chat=Chat(id=int(method.chat_id), type="private"),
                caption=method.caption,
                photo=[PhotoSize(file_id=file_id, file_unique_id=f"u{file_id}", width=800, height=600)],
            )
        if isinstance(method, SendMessage):
            return Message(
                message_id=len(self.requests),
                date=datetime.now(UTC),
                chat=Chat(id=int(method.chat_id), type="private"),
                text=method.text,
            )
        return True

    async def stream_content(self, url: str, *args: Any, **kwargs: Any):  # type: ignore[no-untyped-def,override]
        file_id = url.rsplit("/", 1)[-1].removesuffix(".webp")
        yield self.files[file_id]

    async def close(self) -> None:
        return None

    def sent_texts(self) -> list[str]:
        return [m.text for m in self.requests if isinstance(m, SendMessage)]

    def sent_photos(self) -> list[SendPhoto]:
        return [m for m in self.requests if isinstance(m, SendPhoto)]


# --- infrastructure -------------------------------------------------------------------------
@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        bot_token="123456:TEST-TOKEN",
        bot_username="premora_test_bot",
        admin_user_ids=[ADMIN_ID],
        database_url=TEST_DATABASE_URL,
        environment="test",
        log_json=False,
        wallet_topup_options=[50, 100, 250],
    )


@pytest.fixture(scope="session")
async def engine() -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(TEST_DATABASE_URL)
    try:
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
    except OSError as exc:  # pragma: no cover - environment problem
        pytest.exit(f"PostgreSQL is not reachable at TEST_DATABASE_URL: {exc}", returncode=2)
    yield eng
    await eng.dispose()


@pytest.fixture
async def session_factory(engine: AsyncEngine) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    tables = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    factory = create_session_factory(engine)
    async with factory() as s:
        await ensure_reference_data(s)
    yield factory


@pytest.fixture
def gateway() -> FakeGateway:
    return FakeGateway()


@pytest.fixture
def bot_session() -> RecordingSession:
    return RecordingSession()


@pytest.fixture
def bot(bot_session: RecordingSession) -> Bot:
    from aiogram.client.default import DefaultBotProperties

    return Bot("123456:TEST-TOKEN", session=bot_session, default=DefaultBotProperties(parse_mode="HTML"))


@pytest.fixture
def ctx(
    settings: Settings, bot: Bot, session_factory: async_sessionmaker[AsyncSession], gateway: FakeGateway
) -> AppContext:
    return AppContext(
        settings=settings,
        bot=bot,
        session_factory=session_factory,
        gateway=gateway,
        registry=FulfillmentRegistry(),
        notifier=NotificationService(bot, settings.admin_user_ids),
        settings_cache=SettingsCache(),
    )


@pytest.fixture
async def services(ctx: AppContext) -> AsyncIterator[Services]:
    async with ctx.session_factory() as session:
        yield Services(session, ctx)


# --- data helpers -----------------------------------------------------------------------------
def tg_user(user_id: int = 1001, *, lang: str | None = "en", username: str | None = "alice") -> TgUser:
    return TgUser(id=user_id, is_bot=False, first_name="Alice", username=username, language_code=lang)


async def register(services: Services, user_id: int = 1001, **kwargs: Any):  # type: ignore[no-untyped-def]
    result = await services.users.get_or_create(tg_user(user_id, **kwargs))
    await services.session.commit()
    return result.user


async def make_product(
    services: Services,
    *,
    category: str = "stars",
    price: int = 120,
    stock: int | None = None,
    delivery: DeliveryMethod = DeliveryMethod.MANUAL,
    fulfillment_data: dict[str, Any] | None = None,
) -> tuple[Product, ProductVariant]:
    products = ProductService(services.session)
    category_obj = await products.get_category_by_slug(category)
    product = await products.create_product(
        category_id=category_obj.id,
        name="Telegram Stars",
        description="Stars pack",
        delivery_method=delivery,
        actor_id=ADMIN_ID,
    )
    variant = await products.add_variant(
        product.id,
        name="100 Stars",
        quantity=100,
        price=price,
        fulfillment_data=fulfillment_data,
        actor_id=ADMIN_ID,
    )
    if stock is not None:
        await products.set_variant_stock(variant.id, stock, actor_id=ADMIN_ID)
    return product, variant


@pytest.fixture
def dispatcher(ctx: AppContext) -> Iterator[Dispatcher]:
    """The production dispatcher; module-level routers are detached again after each test."""
    from aiogram.fsm.storage.memory import MemoryStorage

    from app.main import build_dispatcher

    dp = build_dispatcher(ctx, MemoryStorage())
    yield dp

    def detach(router: Router) -> None:
        for child in router.sub_routers:
            detach(child)
            child._parent_router = None
        router.sub_routers.clear()

    detach(dp)


def sign_init_data(fields: dict[str, str], bot_token: str) -> str:
    """Build a Telegram WebApp ``initData`` string signed the way Telegram signs it."""
    import hashlib
    import hmac
    from urllib.parse import urlencode

    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    digest = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": digest})


def init_data_for(
    user_id: int = 1001,
    *,
    bot_token: str = "123456:TEST-TOKEN",  # noqa: S107 - fake test token
    username: str | None = "alice",
    lang: str = "en",
    auth_date: int | None = None,
    start_param: str | None = None,
) -> str:
    import json
    import time

    user = {"id": user_id, "first_name": "Alice", "language_code": lang}
    if username:
        user["username"] = username
    fields = {
        "user": json.dumps(user, separators=(",", ":")),
        "auth_date": str(auth_date if auth_date is not None else int(time.time())),
        "query_id": "AAH-test",
    }
    if start_param:
        fields["start_param"] = start_param
    return sign_init_data(fields, bot_token)


class ApiClient:
    """aiohttp TestClient wrapper that signs every Mini App request as one Telegram user."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self.init_data: str | None = None

    def login(self, user_id: int = 1001, **kwargs: Any) -> ApiClient:
        self.init_data = init_data_for(user_id, **kwargs)
        return self

    def _headers(self, extra: dict[str, str] | None) -> dict[str, str]:
        headers = dict(extra or {})
        if self.init_data is not None:
            headers["Authorization"] = f"tma {self.init_data}"
        return headers

    async def request(self, method: str, path: str, *, headers: dict[str, str] | None = None, **kw: Any):  # type: ignore[no-untyped-def]
        return await self.client.request(method, path, headers=self._headers(headers), **kw)

    async def get(self, path: str, **kw: Any):  # type: ignore[no-untyped-def]
        return await self.request("GET", path, **kw)

    async def post(self, path: str, **kw: Any):  # type: ignore[no-untyped-def]
        return await self.request("POST", path, **kw)

    async def patch(self, path: str, **kw: Any):  # type: ignore[no-untyped-def]
        return await self.request("PATCH", path, **kw)


@pytest.fixture
async def api(ctx: AppContext) -> AsyncIterator[ApiClient]:
    from aiohttp.test_utils import TestClient, TestServer

    from app.web.server import build_web_app

    async with TestClient(TestServer(build_web_app(ctx))) as client:
        yield ApiClient(client)
