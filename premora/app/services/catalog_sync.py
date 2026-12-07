"""The Telegram catalog: Stars, Premium and gifts, priced from what each costs in Stars.

An admin puts each category on sale once from /admin → Products (one button per category). From
then on a background refresh keeps it right:

* gifts follow ``getAvailableGifts``: new gifts go on sale (admins are told), and gifts the bot can
  no longer send (sold out, Premium-only, over the per-sender limit) are hidden;
* no Stars, Premium or gift package sells below its Stars cost (admins are told when a price is
  raised); a package an admin removed is not added back.

Price = Stars × ``STAR_PRICE`` × (100 + ``PRICE_MARKUP_PERCENT``)%, rounded up to 100 so'm.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from aiogram.exceptions import TelegramAPIError
from aiogram.types import Gift

from app.database.models import DeliveryMethod, ProductVariant
from app.logger import get_logger
from app.services.product_service import (
    PREMIUM_GIFT_STAR_COST,
    GiftSync,
    Package,
    PackageSpec,
    PackageSync,
    TelegramGiftInfo,
    gift_price,
)
from app.utils.text import money

if TYPE_CHECKING:
    from app.services.container import AppContext, Services

__all__ = [
    "PREMIUM",
    "SPECS",
    "STARS",
    "catalog_sync_loop",
    "gift_price",
    "refresh_catalog",
    "sync_gifts",
    "sync_packages",
]

log = get_logger(__name__)
REFRESH_INTERVAL = 6 * 60 * 60
SYSTEM_ACTOR = 0
STAR_PACKAGES = (50, 100, 250, 500, 1000, 2500)


def _months(variant: ProductVariant) -> int:
    return int((variant.fulfillment_data or {}).get("month_count", 0))


PREMIUM = PackageSpec(
    category_slug="premium",
    delivery_method=DeliveryMethod.TELEGRAM_PREMIUM_GIFT,
    product_name="Telegram Premium",
    description="Official Telegram Premium subscription, gifted to the account by the bot.",
    packages=tuple(
        Package(
            key=months,
            name=f"{months} months",
            quantity=months,
            star_cost=cost,
            fulfillment_data={"month_count": months, "popular": months == 3},
        )
        for months, cost in PREMIUM_GIFT_STAR_COST.items()
    ),
    key=_months,
    star_cost=lambda v: PREMIUM_GIFT_STAR_COST.get(_months(v), 0),
)

# Telegram has no Bot API method that sends Stars to a user: an operator delivers them by hand.
STARS = PackageSpec(
    category_slug="stars",
    delivery_method=DeliveryMethod.MANUAL,
    product_name="Telegram Stars",
    description="Telegram Stars sent to the account by our team, usually within minutes.",
    packages=tuple(
        Package(key=n, name=f"{n} Stars", quantity=n, star_cost=n, fulfillment_data={"popular": n == 100})
        for n in STAR_PACKAGES
    ),
    key=lambda v: v.quantity,
    star_cost=lambda v: v.quantity,
)

SPECS: dict[str, PackageSpec] = {spec.category_slug: spec for spec in (STARS, PREMIUM)}


# --- Stars and Premium -----------------------------------------------------------------------------
async def sync_packages(
    services: Services, spec: PackageSpec, *, actor_id: int, create: bool
) -> PackageSync | None:
    settings = services.ctx.settings
    return await services.products.sync_packages(
        spec,
        star_price=settings.star_price,
        markup_percent=settings.markup_percent,
        actor_id=actor_id,
        create=create,
    )


# --- gifts -----------------------------------------------------------------------------------------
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
        star_price=settings.star_price,
        markup_percent=settings.markup_percent,
        actor_id=actor_id,
    )


# --- background refresh ----------------------------------------------------------------------------
def _line(variant: ProductVariant) -> str:
    return f"{variant.name} — {money(variant.price)}"


async def refresh_catalog(ctx: AppContext) -> None:
    """One background pass over everything an admin has put on sale; tells admins what changed."""
    from app.services.container import Services

    new: list[str] = []
    raised: list[str] = []
    async with ctx.session_factory() as session:
        services = Services(session, ctx)
        for spec in SPECS.values():
            packages = await sync_packages(services, spec, actor_id=SYSTEM_ACTOR, create=False)
            if packages is not None:
                raised += [f"{packages.product.name}: {_line(v)}" for v in packages.raised]
        try:
            gifts = await sync_gifts(services, actor_id=SYSTEM_ACTOR, create_product=False)
        except TelegramAPIError as exc:
            log.warning("gifts.refresh_failed", error=str(exc))
            gifts = None
        if gifts is not None:
            new = [_line(v) for v in gifts.created]
            raised += [f"{gifts.product.name}: {_line(v)}" for v in gifts.raised]
    if new:
        await ctx.notifier.to_admins(
            "🎁 <b>New Telegram gifts are on sale</b>\n"
            + "\n".join(new)
            + "\n\nAny price can be changed in /admin → Products."
        )
        log.info("gifts.new", count=len(new))
    if raised:
        await ctx.notifier.to_admins(
            "💰 <b>Prices raised to cover their Stars cost</b>\n"
            + "\n".join(raised)
            + "\n\nA package never sells below Stars × STAR_PRICE."
        )
        log.info("catalog.prices_raised", count=len(raised))


async def catalog_sync_loop(ctx: AppContext, interval: float = REFRESH_INTERVAL) -> None:
    while True:
        try:
            await refresh_catalog(ctx)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("catalog.refresh_failed")
        await asyncio.sleep(interval)
