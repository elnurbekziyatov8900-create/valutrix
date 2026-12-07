"""Stars and Premium packages put on sale from /admin, priced from what they cost in Stars."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from aiogram import Dispatcher
from aiogram.methods import AnswerCallbackQuery
from aiogram.types import CallbackQuery, Chat, Message, Update
from aiogram.types import User as TgUser
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import Settings
from app.database.models import DeliveryMethod, Product, ProductVariant
from app.services.catalog_sync import PREMIUM, STARS, refresh_catalog, sync_packages
from app.services.container import AppContext, Services
from tests.conftest import ADMIN_ID, ApiClient, RecordingSession, make_product

# Test settings use the defaults: 250 so'm per Star and a 15% markup.
PREMIUM_PRICES = {3: 287_500, 6: 431_300, 12: 718_800}  # 1000/1500/2500 Stars
STARS_PRICES = {50: 14_400, 100: 28_800, 250: 71_900, 500: 143_800, 1000: 287_500, 2500: 718_800}


async def products_in(services: Services, slug: str) -> list[Product]:
    category = await services.products.repo.get_category_by_slug(slug)
    assert category is not None
    stmt = (
        select(Product)
        .options(selectinload(Product.variants))
        .where(Product.category_id == category.id, Product.is_archived.is_(False))
        .execution_options(populate_existing=True)
    )
    return list((await services.session.execute(stmt)).scalars())


async def variant_prices(services: Services, product_id: int) -> dict[int, int]:
    stmt = (
        select(ProductVariant)
        .where(ProductVariant.product_id == product_id)
        .execution_options(populate_existing=True)
    )
    return {v.quantity: v.price for v in (await services.session.execute(stmt)).scalars()}


# --- admin puts packages on sale ---------------------------------------------------------------------
async def test_premium_goes_on_sale_with_prices_from_its_stars_cost(services: Services) -> None:
    result = await sync_packages(services, PREMIUM, actor_id=ADMIN_ID, create=True)

    assert result is not None and len(result.created) == 3
    [product] = await products_in(services, "premium")
    assert product.delivery_method is DeliveryMethod.TELEGRAM_PREMIUM_GIFT
    assert await variant_prices(services, product.id) == PREMIUM_PRICES
    three = next(v for v in product.variants if v.quantity == 3)
    assert three.fulfillment_data["month_count"] == 3 and three.fulfillment_data["popular"] is True


async def test_stars_packages_go_on_sale_for_manual_delivery(services: Services) -> None:
    await sync_packages(services, STARS, actor_id=ADMIN_ID, create=True)

    [product] = await products_in(services, "stars")
    assert product.delivery_method is DeliveryMethod.MANUAL
    assert await variant_prices(services, product.id) == STARS_PRICES


async def test_an_existing_product_is_completed_not_duplicated(services: Services) -> None:
    """A demo Premium product: a price below cost is raised, a higher own price is kept, gaps filled."""
    product, three = await make_product(
        services,
        category="premium",
        price=239_000,  # below the 250 000 so'm that 1000 Stars cost
        delivery=DeliveryMethod.TELEGRAM_PREMIUM_GIFT,
        fulfillment_data={"month_count": 3},
    )
    three.quantity = 3
    await services.products.add_variant(
        product.id,
        name="6 months",
        quantity=6,
        price=500_000,
        fulfillment_data={"month_count": 6},
        actor_id=ADMIN_ID,
    )
    await services.session.commit()

    result = await sync_packages(services, PREMIUM, actor_id=ADMIN_ID, create=True)

    assert result is not None
    assert [v.quantity for v in result.created] == [12]
    assert [v.id for v in result.raised] == [three.id]
    assert len(await products_in(services, "premium")) == 1
    assert await variant_prices(services, product.id) == {3: 287_500, 6: 500_000, 12: 718_800}


# --- background refresh ----------------------------------------------------------------------------
async def test_refresh_does_not_put_anything_on_sale_by_itself(ctx: AppContext, services: Services) -> None:
    await refresh_catalog(ctx)

    assert await products_in(services, "premium") == []
    assert await products_in(services, "stars") == []


async def test_refresh_keeps_a_removed_package_removed(ctx: AppContext, services: Services) -> None:
    await sync_packages(services, STARS, actor_id=ADMIN_ID, create=True)
    [product] = await products_in(services, "stars")
    big = next(v for v in product.variants if v.quantity == 2500)
    await services.products.delete_variant(big.id, actor_id=ADMIN_ID)

    await refresh_catalog(ctx)

    assert 2500 not in await variant_prices(services, product.id)


async def test_refresh_raises_a_price_below_cost_and_tells_admins(
    ctx: AppContext, services: Services, bot_session: RecordingSession
) -> None:
    await sync_packages(services, STARS, actor_id=ADMIN_ID, create=True)
    [product] = await products_in(services, "stars")
    hundred = next(v for v in product.variants if v.quantity == 100)
    hundred.price = 20_000  # an admin typo: 100 Stars cost 25 000 so'm
    await services.session.commit()

    await refresh_catalog(ctx)

    assert (await variant_prices(services, product.id))[100] == 28_800
    alerts = [t for t in bot_session.sent_texts() if t and "100 Stars" in t]
    assert len(alerts) == 1 and "28 800 so'm" in alerts[0]


# --- admin panel -----------------------------------------------------------------------------------
def _admin_callback(data: str) -> Update:
    user = TgUser(id=ADMIN_ID, is_bot=False, first_name="Boss", language_code="en")
    msg = Message(message_id=80, date=datetime.now(UTC), chat=Chat(id=ADMIN_ID, type="private"), text="📦")
    return Update(
        update_id=80,
        callback_query=CallbackQuery(id="cq-p", from_user=user, chat_instance="ci", message=msg, data=data),
    )


@pytest.mark.parametrize(("slug", "count"), [("premium", 3), ("stars", 6)])
async def test_admin_button_puts_packages_on_sale(
    ctx: AppContext,
    services: Services,
    bot_session: RecordingSession,
    dispatcher: Dispatcher,
    slug: str,
    count: int,
) -> None:
    from app.keyboards.admin import cb

    category = await services.products.repo.get_category_by_slug(slug)
    assert category is not None

    await dispatcher.feed_update(ctx.bot, _admin_callback(cb("products", "syncpkg", category.id)))

    answers = [m for m in bot_session.requests if isinstance(m, AnswerCallbackQuery)]
    assert answers and f"{count} new" in (answers[0].text or "")
    [product] = await products_in(services, slug)
    assert len(await variant_prices(services, product.id)) == count


# --- settings --------------------------------------------------------------------------------------
def test_price_settings_keep_their_old_gift_names(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIFT_STAR_PRICE", "210")
    monkeypatch.setenv("GIFT_MARKUP_PERCENT", "20")
    old = Settings(
        _env_file=None, bot_token="1:x", bot_username="b", database_url="postgresql://u@localhost/db"
    )  # type: ignore[call-arg]
    assert (old.star_price, old.markup_percent) == (210, 20)

    monkeypatch.setenv("STAR_PRICE", "230")
    monkeypatch.setenv("PRICE_MARKUP_PERCENT", "10")
    new = Settings(
        _env_file=None, bot_token="1:x", bot_username="b", database_url="postgresql://u@localhost/db"
    )  # type: ignore[call-arg]
    assert (new.star_price, new.markup_percent) == (230, 10)


# --- Mini App ----------------------------------------------------------------------------------------
async def test_catalog_describes_standard_products_in_the_customers_language(
    api: ApiClient, services: Services
) -> None:
    await sync_packages(services, PREMIUM, actor_id=ADMIN_ID, create=True)
    custom, _ = await make_product(services, category="stars")  # an admin's own text stays as written

    r = await api.login(1001, lang="uz").get("/api/app/catalog")

    body = await r.json()
    by_slug = {c["slug"]: c for c in body["categories"]}
    assert by_slug["premium"]["products"][0]["description"].startswith("Rasmiy Telegram Premium")
    assert by_slug["stars"]["products"][0]["description"] == custom.description
