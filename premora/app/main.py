"""PREMORA entrypoint: ``python -m app.main``.

Wires settings, database, Redis, the aiogram dispatcher (middlewares + routers), the aiohttp web
server (health checks, partner API, optional webhook) and background jobs, then runs until stopped.
"""

from __future__ import annotations

import asyncio
import contextlib
import signal

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import BotCommand, BotCommandScopeChat, BotCommandScopeDefault
from aiogram.webhook.aiohttp_server import SimpleRequestHandler
from aiohttp import web
from redis.asyncio import Redis

from app import __version__
from app.bootstrap import ensure_reference_data, sync_admins
from app.config import Settings, get_settings
from app.database.session import create_engine, create_session_factory
from app.fulfillment import FulfillmentRegistry
from app.fulfillment.telegram import TelegramGiftProvider, TelegramPremiumGiftProvider
from app.handlers import errors, navigation, orders, payments, products, start, support
from app.handlers.admin import build_admin_router
from app.logger import configure_logging, get_logger
from app.middlewares import DatabaseMiddleware, ThrottlingMiddleware, UserContextMiddleware
from app.services.container import AppContext
from app.services.notification_service import NotificationService
from app.services.settings_service import SettingsCache
from app.services.telegram_gateway import TelegramStarsGateway
from app.tasks import cancel_task, expire_orders_loop, expire_topups_loop
from app.web.server import build_web_app

log = get_logger(__name__)

USER_COMMANDS = {
    "en": [
        ("start", "Main menu"),
        ("support", "Contact support"),
        ("paysupport", "Payment help"),
        ("language", "Change language"),
    ],
    "uz": [
        ("start", "Asosiy menyu"),
        ("support", "Qo'llab-quvvatlash"),
        ("paysupport", "To'lov bo'yicha yordam"),
        ("language", "Tilni o'zgartirish"),
    ],
    "ru": [
        ("start", "Главное меню"),
        ("support", "Поддержка"),
        ("paysupport", "Помощь с оплатой"),
        ("language", "Сменить язык"),
    ],
}


def build_dispatcher(ctx: AppContext, storage: BaseStorage) -> Dispatcher:
    dp = Dispatcher(storage=storage)

    # One DB session per update (outer: wraps filters too, so handlers and filters share it).
    dp.update.outer_middleware(DatabaseMiddleware(ctx))
    throttling = ThrottlingMiddleware(
        limit=ctx.settings.rate_limit_updates,
        window=ctx.settings.rate_limit_window_seconds,
        redis=ctx.redis,
        exempt_ids=set(ctx.settings.admin_user_ids),
    )
    user_context = UserContextMiddleware()
    for observer in (dp.message, dp.callback_query):
        observer.outer_middleware(throttling)
        observer.outer_middleware(user_context)
    dp.pre_checkout_query.outer_middleware(user_context)

    dp.include_router(errors.router)
    dp.include_routers(
        start.router, navigation.router, products.router, payments.router, orders.router, support.router
    )
    dp.include_router(build_admin_router())
    dp.include_router(errors.fallback_router)  # must stay last
    return dp


async def set_commands(bot: Bot, settings: Settings) -> None:
    for lang, commands in USER_COMMANDS.items():
        await bot.set_my_commands(
            [BotCommand(command=c, description=d) for c, d in commands],
            scope=BotCommandScopeDefault(),
            language_code=None if lang == "en" else lang,
        )
    admin_commands = [BotCommand(command=c, description=d) for c, d in USER_COMMANDS["en"]]
    admin_commands.append(BotCommand(command="admin", description="Admin panel"))
    for admin_id in settings.admin_user_ids:
        try:
            await bot.set_my_commands(admin_commands, scope=BotCommandScopeChat(chat_id=admin_id))
        except Exception as exc:  # admin has not started the bot yet
            log.info("commands.admin_scope_skipped", admin_id=admin_id, error=str(exc))


async def run() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    log.info(
        "premora.starting",
        version=__version__,
        environment=settings.environment,
        mode="webhook" if settings.use_webhook else "polling",
    )

    engine = create_engine(settings)
    session_factory = create_session_factory(engine)

    redis: Redis | None = None
    storage: BaseStorage
    if settings.redis_url:
        redis = Redis.from_url(settings.redis_url, decode_responses=False)
        storage = RedisStorage(redis=redis)
    else:
        log.warning("redis.disabled", hint="FSM state is in memory and lost on restart")
        storage = MemoryStorage()

    bot = Bot(settings.bot_token.get_secret_value(), default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    ctx = AppContext(
        settings=settings,
        bot=bot,
        session_factory=session_factory,
        gateway=TelegramStarsGateway(bot),
        registry=FulfillmentRegistry([TelegramPremiumGiftProvider(bot), TelegramGiftProvider(bot)]),
        notifier=NotificationService(bot, settings.admin_user_ids),
        settings_cache=SettingsCache(),
        redis=redis,
    )
    dp = build_dispatcher(ctx, storage)

    async with session_factory() as session:
        await ensure_reference_data(session)
        await sync_admins(session, settings.admin_user_ids)

    me = await bot.get_me()
    if me.username and me.username.lower() != settings.bot_username.lower():
        log.warning("bot_username.mismatch", configured=settings.bot_username, actual=me.username)
    await set_commands(bot, settings)

    web_app = build_web_app(ctx)
    allowed_updates = dp.resolve_used_update_types()
    secret = settings.webhook_secret.get_secret_value() if settings.webhook_secret else None
    if settings.use_webhook:
        SimpleRequestHandler(dispatcher=dp, bot=bot, secret_token=secret).register(
            web_app, path=settings.webhook_path
        )
    runner = web.AppRunner(web_app, access_log=None)
    await runner.setup()
    await web.TCPSite(runner, settings.web_host, settings.port).start()
    log.info("web.started", host=settings.web_host, port=settings.port)

    expiry_task = asyncio.create_task(expire_orders_loop(ctx), name="expire-orders")
    topup_expiry_task = asyncio.create_task(expire_topups_loop(ctx), name="expire-topups")
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, stop.set)

    try:
        if settings.use_webhook:
            await bot.set_webhook(
                settings.webhook_url,
                secret_token=secret,
                allowed_updates=allowed_updates,
                drop_pending_updates=False,
            )
            log.info("webhook.set", path=settings.webhook_path)
            await stop.wait()
        else:
            await bot.delete_webhook(drop_pending_updates=False)
            polling = asyncio.create_task(
                dp.start_polling(bot, allowed_updates=allowed_updates, handle_signals=False)
            )
            stopper = asyncio.create_task(stop.wait())
            done, _ = await asyncio.wait({polling, stopper}, return_when=asyncio.FIRST_COMPLETED)
            if polling not in done:
                await dp.stop_polling()
                await polling
            stopper.cancel()
    finally:
        log.info("premora.stopping")
        await cancel_task(expiry_task)
        await cancel_task(topup_expiry_task)
        await runner.cleanup()
        await dp.storage.close()
        await bot.session.close()
        if redis is not None:
            await redis.aclose()
        await engine.dispose()
        log.info("premora.stopped")


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
