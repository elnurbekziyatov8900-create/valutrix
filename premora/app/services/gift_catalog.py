"""Telegram gifts for sale: what ``getAvailableGifts`` offers, kept in step with the catalog.

An admin turns gifts on once with "Sync Telegram gifts" in /admin → Products. From then on the
list is refreshed in the background: new gifts go on sale (admins are told), and gifts the bot can
no longer send (sold out, Premium-only, over the per-sender limit) are hidden.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from aiogram.exceptions import TelegramAPIError
from aiogram.types import Gift

from app.logger import get_logger
from app.services.product_service import GiftSync, TelegramGiftInfo, gift_price
from app.utils.text import money

if TYPE_CHECKING:
    from app.services.container import AppContext, Services

__all__ = ["gift_price", "gift_sync_loop", "refresh_gifts", "sync_gifts"]

log = get_logger(__name__)
REFRESH_INTERVAL = 6 * 60 * 60


def can_send(gift: Gift) -> bool:
    """A bot can send this gift right now (bots are never Premium subscribers)."""
    if gift.is_premium:
        return False
    if gift.remaining_count is not None and gift.remaining_count <= 0:
        return False
    return not (gift.personal_remaining_count is not None and gift.personal_remaining_count <= 0)


def gift_info(gift: Gift) -> TelegramGiftInfo:
    sticker = gift.sticker
    if sticker.thumbnail is not None:
        thumb: str | None = sticker.thumbnail.file_id
    elif not sticker.is_animated and not sticker.is_video:
        thumb = sticker.file_id  # a static sticker is a .webp picture itself
    else:
        thumb = None
    return TelegramGiftInfo(
        gift_id=gift.id, star_count=gift.star_count, emoji=sticker.emoji or "🎁", thumb_file_id=thumb
    )


async def sync_gifts(services: Services, *, actor_id: int, create_product: bool) -> GiftSync | None:
    """Fetch Telegram's gifts and mirror them; ``None`` when gifts are not on sale and not asked for."""
    if not create_product and await services.products.gift_product() is None:
        return None
    gifts = await services.ctx.bot.get_available_gifts()
    settings = services.ctx.settings
    return await services.products.sync_telegram_gifts(
        [gift_info(g) for g in gifts.gifts if can_send(g)],
        star_price=settings.gift_star_price,
        markup_percent=settings.gift_markup_percent,
        actor_id=actor_id,
    )


async def refresh_gifts(ctx: AppContext) -> None:
    """One background refresh; tells admins which gifts went on sale."""
    from app.services.container import Services

    async with ctx.session_factory() as session:
        result = await sync_gifts(Services(session, ctx), actor_id=0, create_product=False)
        if result is None or not result.created:
            return
        lines = [f"{v.name} — {money(v.price)}" for v in result.created]
    await ctx.notifier.to_admins(
        "🎁 <b>New Telegram gifts are on sale</b>\n"
        + "\n".join(lines)
        + "\n\nAny price can be changed in /admin → Products."
    )
    log.info("gifts.new", count=len(result.created))


async def gift_sync_loop(ctx: AppContext, interval: float = REFRESH_INTERVAL) -> None:
    while True:
        try:
            await refresh_gifts(ctx)
        except asyncio.CancelledError:
            raise
        except TelegramAPIError as exc:
            log.warning("gifts.refresh_failed", error=str(exc))
        except Exception:
            log.exception("gifts.refresh_failed")
        await asyncio.sleep(interval)
