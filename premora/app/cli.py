"""Operator CLI: ``python -m app.cli <command>``.

Commands
--------
seed [--demo]                 reference categories + the Birthday bot referral source;
                              ``--demo`` also adds example products (review prices before enabling!)
source <code> <name> [bot]    create a referral source (a partner bot or campaign channel)
api-key <code>                rotate the partner API key of a source (printed once)
links                         print deep links for every source
stats                         referral statistics per source
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.bootstrap import ensure_reference_data
from app.config import SHOP_CURRENCY, get_settings
from app.database.models import DeliveryMethod
from app.database.repositories import CatalogRepository
from app.database.session import create_engine, create_session_factory
from app.services.errors import PremoraError
from app.services.product_service import PREMIUM_GIFT_STAR_COST, ProductService
from app.services.referral_service import ReferralService

SYSTEM_ACTOR = 0

# The owner's partner bot that sends users to PREMORA via ?start=source_<code>.
# More sources can be added later in /admin → Referral Sources or with ``python -m app.cli source``.
PARTNER_SOURCES = [
    ("birthday", "Birthday bot", None),
]


def _referrals(session: AsyncSession) -> ReferralService:
    return ReferralService(session, get_settings().bot_username)


async def _seed(session: AsyncSession, demo: bool) -> None:
    await ensure_reference_data(session)
    referrals = _referrals(session)
    existing = {s.code for s in await referrals.list_sources()}
    for code, name, bot in PARTNER_SOURCES:
        if code not in existing:
            await referrals.create_source(code, name, bot, actor_id=SYSTEM_ACTOR)
            print(f"+ referral source {code}")
    if demo:
        await _seed_demo_products(session)
    print("Seed complete.")


# demo — review before selling (so'm).
DEMO_PREMIUM_PRICES = {3: 239_000, 6: 319_000, 12: 549_000}
DEMO_STARS_PRICES = {50: 13_000, 100: 25_000, 250: 62_000, 500: 122_000, 1000: 240_000}


async def _seed_demo_products(session: AsyncSession) -> None:
    catalog = CatalogRepository(session)
    products = ProductService(session)
    premium = await catalog.get_category_by_slug("premium")
    stars = await catalog.get_category_by_slug("stars")
    assert premium is not None and stars is not None
    existing = await catalog.list_products(premium.id, only_available=False)
    if any(p.currency == SHOP_CURRENCY for p in existing):
        print("Demo products already exist — skipped.")
        return

    product = await products.create_product(
        category_id=premium.id,
        name="Telegram Premium",
        description="Official Telegram Premium subscription, gifted to your account by the bot.",
        delivery_method=DeliveryMethod.TELEGRAM_PREMIUM_GIFT,
        actor_id=SYSTEM_ACTOR,
    )
    # demo — review before selling. Prices in so'm; adjust in /admin → Products.
    for months in PREMIUM_GIFT_STAR_COST:
        await products.add_variant(
            product.id,
            name=f"{months} months",
            quantity=months,
            price=DEMO_PREMIUM_PRICES[months],
            fulfillment_data={"month_count": months, "popular": months == 3},
            actor_id=SYSTEM_ACTOR,
        )
    print("+ demo product Telegram Premium (3/6/12 months)")

    stars_product = await products.create_product(
        category_id=stars.id,
        name="Telegram Stars",
        description="Stars delivered manually by our team (usually within minutes).",
        delivery_method=DeliveryMethod.MANUAL,
        actor_id=SYSTEM_ACTOR,
    )
    # demo — review before selling. Delivered manually (Fragment) by the operator.
    for amount, price in DEMO_STARS_PRICES.items():
        await products.add_variant(
            stars_product.id,
            name=f"{amount} Stars",
            quantity=amount,
            price=price,
            fulfillment_data={"popular": amount == 100},
            actor_id=SYSTEM_ACTOR,
        )
    print("+ demo product Telegram Stars (50–1000, so'm prices — review in /admin)")


async def _source(session: AsyncSession, code: str, name: str, bot: str | None) -> None:
    referrals = _referrals(session)
    source = await referrals.create_source(code, name, bot, actor_id=SYSTEM_ACTOR)
    print(f"Created source {source.code}: {referrals.deep_link(source.code)}")


async def _api_key(session: AsyncSession, code: str) -> None:
    referrals = _referrals(session)
    source = await referrals.repo.get_source_by_code(code.lower())
    if source is None:
        raise SystemExit(f"Unknown source: {code}")
    key = await referrals.rotate_api_key(source.id, actor_id=SYSTEM_ACTOR)
    print(f"New API key for {source.code} (store it in the partner bot's env, it is not shown again):")
    print(key)


async def _links(session: AsyncSession) -> None:
    referrals = _referrals(session)
    for source in await referrals.list_sources():
        state = "active" if source.is_active else "disabled"
        print(f"{source.code:<14} {state:<9} {referrals.deep_link(source.code)}")


async def _stats(session: AsyncSession) -> None:
    rows = await _referrals(session).stats()
    print(f"{'source':<14}{'users':>8}{'buyers':>8}{'orders':>8}{'revenue':>10}{'conv%':>8}")
    for r in rows:
        print(
            f"{r.code:<14}{r.users:>8}{r.buyers:>8}{r.purchases:>8}{r.revenue:>10}{r.conversion_rate:>8.1f}"
        )


async def _run(action: Callable[[AsyncSession], Awaitable[None]]) -> None:
    engine = create_engine(get_settings())
    try:
        async with create_session_factory(engine)() as session:
            await action(session)
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="PREMORA operator tools")
    sub = parser.add_subparsers(dest="command", required=True)
    seed = sub.add_parser("seed")
    seed.add_argument("--demo", action="store_true", help="also create example products")
    source = sub.add_parser("source")
    source.add_argument("code")
    source.add_argument("name")
    source.add_argument("bot", nargs="?")
    key = sub.add_parser("api-key")
    key.add_argument("code")
    sub.add_parser("links")
    sub.add_parser("stats")
    args = parser.parse_args(argv)

    actions: dict[str, Callable[[AsyncSession], Awaitable[None]]] = {
        "seed": lambda s: _seed(s, args.demo),
        "source": lambda s: _source(s, args.code, args.name, args.bot),
        "api-key": lambda s: _api_key(s, args.code),
        "links": _links,
        "stats": _stats,
    }
    try:
        asyncio.run(_run(actions[args.command]))
    except PremoraError as exc:
        print(f"Error: {exc.i18n_key or exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
