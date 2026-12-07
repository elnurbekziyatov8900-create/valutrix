"""Background jobs (run inside the bot process)."""

from __future__ import annotations

import asyncio
import contextlib

from app.i18n import Translator
from app.logger import get_logger
from app.services.container import AppContext, Services

log = get_logger(__name__)


async def expire_orders_loop(ctx: AppContext, interval: float = 60.0) -> None:
    """Cancel unpaid orders past their deadline and tell the customer (once)."""
    while True:
        try:
            async with ctx.session_factory() as session:
                services = Services(session, ctx)
                expired = await services.orders.expire_stale_orders()
                for order in expired:
                    user = await services.users.repo.get(order.user_id)
                    if user is None:
                        continue
                    t = Translator(user.language_code)
                    await ctx.notifier.to_user(
                        user.user_id, t("order.expired_notice", order_id=order.public_id)
                    )
                if expired:
                    log.info("orders.expired", count=len(expired))
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("orders.expire_failed")
        await asyncio.sleep(interval)


async def bot_stars_watch_loop(ctx: AppContext, interval: float = 600.0) -> None:
    """Warn admins when the bot's Stars balance runs low; deliver orders that waited for Stars."""
    from app.services.bot_stars_service import BotStarsWatch

    watch = BotStarsWatch()
    while True:
        try:
            await watch.check(ctx)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("bot_stars.watch_failed")
        await asyncio.sleep(interval)


async def expire_topups_loop(ctx: AppContext, interval: float = 60.0) -> None:
    """Cancel unpaid top-ups past their deadline (receipts under review are kept)."""
    while True:
        try:
            async with ctx.session_factory() as session:
                expired = await Services(session, ctx).topups.expire_stale()
                if expired:
                    log.info("topups.expired", count=len(expired))
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("topups.expire_failed")
        await asyncio.sleep(interval)


async def cancel_task(task: asyncio.Task[None]) -> None:
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
