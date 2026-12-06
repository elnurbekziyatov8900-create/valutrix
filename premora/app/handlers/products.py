from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.database.models import ProductCategory, User
from app.filters import MenuButton
from app.handlers.common import show
from app.handlers.screens import render_checkout
from app.handlers.views import product_card, variant_card
from app.i18n import Translator
from app.keyboards.callbacks import BuyCB, CategoryCB, NavCB, ProductCB, VariantCB
from app.keyboards.user import categories_kb, products_kb
from app.services.container import Services
from app.utils.text import esc

router = Router(name="products")
router.message.filter(F.chat.type == "private")


async def _show_all(event: Message | CallbackQuery, services: Services, t: Translator) -> None:
    categories = await services.products.list_categories()
    if not categories:
        await show(event, t("catalog.empty"))
        return
    await show(event, t("catalog.all_title"), categories_kb(t, categories))


async def _show_category(
    event: Message | CallbackQuery, services: Services, t: Translator, category: ProductCategory | None
) -> None:
    if category is None:
        await show(event, t("catalog.empty"))
        return
    products = await services.products.list_products(category.id)
    if not products:
        await show(event, t("catalog.empty"), products_kb(t, [], NavCB(action="all").pack()))
        return
    if len(products) == 1:  # skip a needless step: open the only product directly
        await _show_product(event, services, t, products[0].id, back=NavCB(action="all").pack())
        return
    text = t(
        "catalog.category_title",
        emoji=category.emoji,
        name=esc(category.name),
        description=esc(category.description),
    )
    await show(event, text, products_kb(t, products, NavCB(action="all").pack()))


async def _show_product(
    event: Message | CallbackQuery, services: Services, t: Translator, product_id: int, *, back: str | None
) -> None:
    product = await services.products.get_available_product(product_id)
    variants = services.products.visible_variants(product)
    if not variants:
        await show(event, t("catalog.empty"), products_kb(t, [], back))
        return
    auto = bool(await services.config.get("auto_fulfillment"))
    text, markup = product_card(t, product, variants, auto_enabled=auto, back=back)
    await show(event, text, markup, photo=product.image_file_id)


async def _menu_category(
    message: Message, state: FSMContext, services: Services, t: Translator, slug: str
) -> None:
    await state.clear()
    await _show_category(message, services, t, await services.products.get_category_by_slug(slug))


@router.message(MenuButton("menu.premium"))
async def menu_premium(message: Message, state: FSMContext, services: Services, t: Translator) -> None:
    await _menu_category(message, state, services, t, "premium")


@router.message(MenuButton("menu.stars"))
async def menu_stars(message: Message, state: FSMContext, services: Services, t: Translator) -> None:
    await _menu_category(message, state, services, t, "stars")


@router.message(MenuButton("menu.gifts"))
async def menu_gifts(message: Message, state: FSMContext, services: Services, t: Translator) -> None:
    await _menu_category(message, state, services, t, "gifts")


@router.message(MenuButton("menu.all"))
async def menu_all(message: Message, state: FSMContext, services: Services, t: Translator) -> None:
    await state.clear()
    await _show_all(message, services, t)


@router.callback_query(NavCB.filter(F.action == "all"))
async def cb_all(callback: CallbackQuery, services: Services, t: Translator) -> None:
    await _show_all(callback, services, t)


@router.callback_query(CategoryCB.filter())
async def cb_category(
    callback: CallbackQuery, callback_data: CategoryCB, services: Services, t: Translator
) -> None:
    category = await services.products.repo.get_category(callback_data.category_id)
    await _show_category(callback, services, t, category if category and category.is_active else None)


@router.callback_query(ProductCB.filter())
async def cb_product(
    callback: CallbackQuery, callback_data: ProductCB, services: Services, t: Translator
) -> None:
    product = await services.products.get_available_product(callback_data.product_id)
    siblings = await services.products.list_products(product.category_id)
    back = (
        CategoryCB(category_id=product.category_id).pack()
        if len(siblings) > 1
        else NavCB(action="all").pack()
    )
    await _show_product(callback, services, t, product.id, back=back)


@router.callback_query(VariantCB.filter())
async def cb_variant(
    callback: CallbackQuery, callback_data: VariantCB, services: Services, t: Translator
) -> None:
    variant = await services.products.get_purchasable_variant(callback_data.variant_id)
    auto = bool(await services.config.get("auto_fulfillment"))
    text, markup = variant_card(t, variant, auto_enabled=auto)
    await show(callback, text, markup, photo=variant.product.image_file_id)


@router.callback_query(BuyCB.filter())
async def cb_buy(
    callback: CallbackQuery, callback_data: BuyCB, services: Services, user: User, t: Translator
) -> None:
    sales_enabled = bool(await services.config.get("sales_enabled"))
    order = await services.orders.create_order(
        user.user_id, callback_data.variant_id, sales_enabled=sales_enabled
    )
    await render_checkout(callback, services, order, user, t)
