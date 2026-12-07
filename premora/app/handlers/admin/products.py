from __future__ import annotations

from typing import Any

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.database.models import DeliveryMethod, Product, ProductVariant
from app.handlers.common import show
from app.keyboards.admin import btn, cancel_kb, cb, confirm_kb, home_row, rows
from app.keyboards.callbacks import AdminCB
from app.services.catalog_sync import SPECS, sync_gifts, sync_packages
from app.services.container import Services
from app.services.errors import ValidationError
from app.states import AdminStates
from app.utils.text import esc, money, truncate

router = Router(name="admin.products")

DELIVERY_LABELS = {
    DeliveryMethod.MANUAL: "👤 Manual (admin delivers)",
    DeliveryMethod.TELEGRAM_PREMIUM_GIFT: "⚡ Auto: Telegram Premium gift",
    DeliveryMethod.TELEGRAM_GIFT: "⚡ Auto: Telegram gift",
}


def _onoff(flag: bool) -> str:
    return "🟢" if flag else "🔴"


def _product_text(p: Product) -> str:
    lines = [
        f"🛍 <b>{esc(p.name)}</b> {_onoff(p.is_active)}",
        "━━━━━━━━━━━━━━━━━━",
        f"📂 Category: {esc(p.category.name)}",
        f"🚚 Delivery: {DELIVERY_LABELS[p.delivery_method]}",
        f"🖼 Image: {'yes' if p.image_file_id else 'no'}",
        f"📝 {esc(truncate(p.description, 400)) or '—'}",
        "",
        "<b>Packages</b>:",
    ]
    for v in p.variants:
        stock = "∞" if v.stock is None else str(v.stock)
        lines.append(
            f"{_onoff(v.is_active)} {esc(v.name)} · qty {v.quantity} · {money(v.price)} · stock {stock}"
        )
    if not p.variants:
        lines.append("— none yet —")
    return "\n".join(lines)


def _product_kb(p: Product):  # type: ignore[no-untyped-def]
    variant_buttons = [
        [btn(truncate(f"{_onoff(v.is_active)} {v.name} · {money(v.price)}", 60), "products", "var", v.id)]
        for v in p.variants
    ]
    return rows(
        *variant_buttons,
        [btn("➕ Add package", "products", "addvar", p.id)],
        [btn("✏️ Name", "products", "ename", p.id), btn("📝 Description", "products", "edesc", p.id)],
        [btn("🖼 Image", "products", "image", p.id), btn("🚚 Delivery", "products", "delivery", p.id)],
        [
            btn("🔴 Disable" if p.is_active else "🟢 Enable", "products", "toggle", p.id),
            btn("🗑 Delete", "products", "delete", p.id),
        ],
        home_row(cb("products", "cat", p.category_id)),
    )


async def _show_product(event: CallbackQuery | Message, services: Services, product_id: int) -> None:
    product = await services.products.admin_get_product(product_id)
    await show(event, _product_text(product), _product_kb(product))


def _variant_text(v: ProductVariant) -> str:
    stock = "unlimited" if v.stock is None else str(v.stock)
    return (
        f"📦 <b>{esc(v.name)}</b> {_onoff(v.is_active)}\n"
        f"🛍 Product: {esc(v.product.name)}\n"
        f"🔢 Quantity: {v.quantity}\n"
        f"💰 Price: {money(v.price)}\n"
        f"📊 Stock: {stock}\n"
        f"⚙️ Delivery data: <code>{esc(v.fulfillment_data or {})}</code>"
    )


async def _show_variant(event: CallbackQuery | Message, services: Services, variant_id: int) -> None:
    v = await services.products.admin_get_variant(variant_id)
    markup = rows(
        [btn("💰 Price", "products", "vprice", v.id), btn("📊 Stock", "products", "vstock", v.id)],
        [
            btn("🔴 Disable" if v.is_active else "🟢 Enable", "products", "vtoggle", v.id),
            btn("🗑 Delete", "products", "vdelete", v.id),
        ],
        home_row(cb("products", "prod", v.product_id)),
    )
    await show(event, _variant_text(v), markup)


def _actor(event: CallbackQuery | Message) -> int:
    assert event.from_user is not None
    return event.from_user.id


# --- browsing ------------------------------------------------------------------------
@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "")))
async def cb_categories(callback: CallbackQuery, state: FSMContext, services: Services) -> None:
    await state.clear()
    categories = await services.products.admin_list_categories()
    buttons = [
        [btn(f"{c.emoji} {c.name} {_onoff(c.is_active)}", "products", "cat", c.id)] for c in categories
    ]
    await show(callback, "🛍 <b>Products</b>\n\nChoose a category:", rows(*buttons, home_row()))


@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "cat")))
async def cb_category(
    callback: CallbackQuery, callback_data: AdminCB, state: FSMContext, services: Services
) -> None:
    await state.clear()
    category = await services.products.repo.get_category(callback_data.id)
    if category is None:
        return
    products = await services.products.admin_list_products(category.id)
    buttons = [
        [btn(truncate(f"{_onoff(p.is_active)} {p.name} ({len(p.variants)})", 60), "products", "prod", p.id)]
        for p in products
    ]
    buttons.append([btn("➕ Add product", "products", "add", category.id)])
    if category.slug == "gifts":
        buttons.append([btn("🎁 Sync Telegram gifts", "products", "syncgifts", category.id)])
    elif category.slug in SPECS:
        buttons.append([btn("🔄 Add standard packages", "products", "syncpkg", category.id)])
    await show(
        callback,
        f"{category.emoji} <b>{esc(category.name)}</b> — {len(products)} products",
        rows(*buttons, home_row(cb("products"))),
    )


@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "prod")))
async def cb_product(
    callback: CallbackQuery, callback_data: AdminCB, state: FSMContext, services: Services
) -> None:
    await state.clear()
    await _show_product(callback, services, callback_data.id)


# --- create product ---------------------------------------------------------------------
@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "add")))
async def cb_add(callback: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    await state.set_state(AdminStates.product_name)
    await state.update_data(category_id=callback_data.id)
    await show(
        callback,
        "🆕 <b>New product</b>\n\nSend the product name:",
        cancel_kb(cb("products", "cat", callback_data.id)),
    )


@router.message(AdminStates.product_name, F.text)
async def add_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=(message.text or "")[:128])
    await state.set_state(AdminStates.product_description)
    await message.answer(
        "📝 Send the product description (or <code>-</code> to skip):", reply_markup=cancel_kb()
    )


@router.message(AdminStates.product_description, F.text)
async def add_description(message: Message, state: FSMContext) -> None:
    description = "" if message.text == "-" else (message.text or "")
    await state.update_data(description=description[:3000])
    buttons = [
        [btn(label, "products", "newdel", extra=method.value)] for method, label in DELIVERY_LABELS.items()
    ]
    await message.answer("🚚 Choose how this product is delivered:", reply_markup=rows(*buttons, home_row()))


@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "newdel")))
async def add_delivery(
    callback: CallbackQuery, callback_data: AdminCB, state: FSMContext, services: Services
) -> None:
    data = await state.get_data()
    if "category_id" not in data or "name" not in data:
        await callback.answer("Session expired, start again.", show_alert=True)
        return
    await state.clear()
    product = await services.products.create_product(
        category_id=int(data["category_id"]),
        name=str(data["name"]),
        description=str(data.get("description", "")),
        delivery_method=DeliveryMethod(callback_data.extra),
        actor_id=callback.from_user.id,
    )
    await _show_product(callback, services, product.id)


# --- edit product ------------------------------------------------------------------------
@router.callback_query(AdminCB.filter((F.section == "products") & F.action.in_({"ename", "edesc", "image"})))
async def cb_edit_field(callback: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    states = {
        "ename": AdminStates.product_edit_name,
        "edesc": AdminStates.product_edit_description,
        "image": AdminStates.product_image,
    }
    prompts = {
        "ename": "✏️ Send the new name:",
        "edesc": "📝 Send the new description:",
        "image": "🖼 Send a photo for the product (or <code>-</code> to remove the image):",
    }
    await state.set_state(states[callback_data.action])
    await state.update_data(product_id=callback_data.id)
    await show(callback, prompts[callback_data.action], cancel_kb(cb("products", "prod", callback_data.id)))


@router.message(AdminStates.product_edit_name, F.text)
async def edit_name(message: Message, state: FSMContext, services: Services) -> None:
    product_id = int((await state.get_data())["product_id"])
    await services.products.update_product(product_id, name=message.text or "", actor_id=_actor(message))
    await state.clear()
    await _show_product(message, services, product_id)


@router.message(AdminStates.product_edit_description, F.text)
async def edit_description(message: Message, state: FSMContext, services: Services) -> None:
    product_id = int((await state.get_data())["product_id"])
    await services.products.update_product(
        product_id, description=message.text or "", actor_id=_actor(message)
    )
    await state.clear()
    await _show_product(message, services, product_id)


@router.message(AdminStates.product_image, F.photo | (F.text == "-"))
async def edit_image(message: Message, state: FSMContext, services: Services) -> None:
    product_id = int((await state.get_data())["product_id"])
    file_id = message.photo[-1].file_id if message.photo else None
    await services.products.update_product(product_id, image_file_id=file_id, actor_id=_actor(message))
    await state.clear()
    await _show_product(message, services, product_id)


@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "delivery")))
async def cb_delivery(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    product = await services.products.admin_get_product(callback_data.id)
    methods = list(DELIVERY_LABELS)
    nxt = methods[(methods.index(product.delivery_method) + 1) % len(methods)]
    await services.products.update_product(product.id, delivery_method=nxt, actor_id=callback.from_user.id)
    await callback.answer(f"Delivery: {DELIVERY_LABELS[nxt]}. Check package settings!", show_alert=True)
    await _show_product(callback, services, product.id)


@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "toggle")))
async def cb_toggle(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    await services.products.toggle_product(callback_data.id, actor_id=callback.from_user.id)
    await _show_product(callback, services, callback_data.id)


@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "delete")))
async def cb_delete(callback: CallbackQuery, callback_data: AdminCB) -> None:
    await show(
        callback,
        "🗑 Delete this product? Past orders keep their history.",
        confirm_kb(
            cb("products", "delete_yes", callback_data.id),
            cb("products", "prod", callback_data.id),
            yes_text="🗑 Delete",
        ),
    )


@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "delete_yes")))
async def cb_delete_yes(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    product = await services.products.admin_get_product(callback_data.id)
    await services.products.delete_product(product.id, actor_id=callback.from_user.id)
    await show(callback, "🗑 Product deleted.", rows(home_row(cb("products", "cat", product.category_id))))


# --- packages (variants) ---------------------------------------------------------------------
@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "addvar")))
async def cb_add_variant(
    callback: CallbackQuery, callback_data: AdminCB, state: FSMContext, services: Services
) -> None:
    product = await services.products.admin_get_product(callback_data.id)
    await state.set_state(AdminStates.variant_name)
    await state.update_data(product_id=product.id)
    hint = {
        DeliveryMethod.TELEGRAM_PREMIUM_GIFT: (
            "\n\nℹ️ For Premium, the quantity is the number of months (3, 6 or 12)."
        ),
        DeliveryMethod.TELEGRAM_GIFT: "\n\nℹ️ You'll be asked for the Telegram gift_id (or use 🎁 Sync).",
    }.get(product.delivery_method, "")
    await show(
        callback,
        f"📦 <b>New package</b> for {esc(product.name)}\n\nSend the package name "
        f"(e.g. <i>3 Months</i>, <i>250 Stars</i>):{hint}",
        cancel_kb(cb("products", "prod", product.id)),
    )


@router.message(AdminStates.variant_name, F.text)
async def variant_name(message: Message, state: FSMContext) -> None:
    await state.update_data(variant_name=(message.text or "")[:64])
    await state.set_state(AdminStates.variant_quantity)
    await message.answer(
        "🔢 Send the quantity (whole number, e.g. 250 for 250 Stars, 3 for 3 months):",
        reply_markup=cancel_kb(),
    )


def _positive_int(text: str | None) -> int:
    value = (text or "").strip().replace(" ", "").replace(",", "")
    if not value.isdigit() or int(value) <= 0:
        raise ValidationError("number", i18n_key="admin.error.bad_number")
    return int(value)


@router.message(AdminStates.variant_quantity, F.text)
async def variant_quantity(message: Message, state: FSMContext) -> None:
    await state.update_data(quantity=_positive_int(message.text))
    await state.set_state(AdminStates.variant_price)
    await message.answer("💰 Send the price in Telegram Stars (⭐):", reply_markup=cancel_kb())


@router.message(AdminStates.variant_price, F.text)
async def variant_price(message: Message, state: FSMContext, services: Services) -> None:
    price = _positive_int(message.text)
    data = await state.get_data()
    product = await services.products.admin_get_product(int(data["product_id"]))
    if product.delivery_method is DeliveryMethod.TELEGRAM_GIFT:
        await state.update_data(price=price)
        await state.set_state(AdminStates.variant_extra)
        await message.answer(
            "🎁 Send the Telegram <b>gift_id</b> for this package:", reply_markup=cancel_kb()
        )
        return
    extra = (
        {"month_count": int(data["quantity"])}
        if product.delivery_method is DeliveryMethod.TELEGRAM_PREMIUM_GIFT
        else {}
    )
    await _create_variant(message, state, services, product.id, data, price, extra)


@router.message(AdminStates.variant_extra, F.text)
async def variant_extra(message: Message, state: FSMContext, services: Services) -> None:
    data = await state.get_data()
    await _create_variant(
        message,
        state,
        services,
        int(data["product_id"]),
        data,
        int(data["price"]),
        {"gift_id": (message.text or "").strip()[:64]},
    )


async def _create_variant(
    message: Message,
    state: FSMContext,
    services: Services,
    product_id: int,
    data: dict[str, Any],
    price: int,
    extra: dict[str, Any],
) -> None:
    await services.products.add_variant(
        product_id,
        name=str(data["variant_name"]),
        quantity=int(data["quantity"]),
        price=price,
        fulfillment_data=extra,
        actor_id=_actor(message),
    )
    await state.clear()
    await _show_product(message, services, product_id)


@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "var")))
async def cb_variant(
    callback: CallbackQuery, callback_data: AdminCB, state: FSMContext, services: Services
) -> None:
    await state.clear()
    await _show_variant(callback, services, callback_data.id)


@router.callback_query(AdminCB.filter((F.section == "products") & F.action.in_({"vprice", "vstock"})))
async def cb_variant_edit(callback: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    if callback_data.action == "vprice":
        await state.set_state(AdminStates.variant_edit_price)
        prompt = "💰 Send the new price in Stars:"
    else:
        await state.set_state(AdminStates.variant_edit_stock)
        prompt = "📊 Send the stock amount (or <code>-</code> for unlimited):"
    await state.update_data(variant_id=callback_data.id)
    await show(callback, prompt, cancel_kb(cb("products", "var", callback_data.id)))


@router.message(AdminStates.variant_edit_price, F.text)
async def variant_edit_price(message: Message, state: FSMContext, services: Services) -> None:
    variant_id = int((await state.get_data())["variant_id"])
    await services.products.update_variant_price(
        variant_id, _positive_int(message.text), actor_id=_actor(message)
    )
    await state.clear()
    await _show_variant(message, services, variant_id)


@router.message(AdminStates.variant_edit_stock, F.text)
async def variant_edit_stock(message: Message, state: FSMContext, services: Services) -> None:
    variant_id = int((await state.get_data())["variant_id"])
    text = (message.text or "").strip()
    stock = None if text == "-" else (0 if text == "0" else _positive_int(text))
    await services.products.set_variant_stock(variant_id, stock, actor_id=_actor(message))
    await state.clear()
    await _show_variant(message, services, variant_id)


@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "vtoggle")))
async def cb_variant_toggle(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    await services.products.toggle_variant(callback_data.id, actor_id=callback.from_user.id)
    await _show_variant(callback, services, callback_data.id)


@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "vdelete")))
async def cb_variant_delete(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    product_id = await services.products.delete_variant(callback_data.id, actor_id=callback.from_user.id)
    await _show_product(callback, services, product_id)


# --- Telegram gifts sync ---------------------------------------------------------------------------
@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "syncgifts")))
async def cb_sync_gifts(callback: CallbackQuery, services: Services) -> None:
    try:
        result = await sync_gifts(services, actor_id=callback.from_user.id, create_product=True)
    except TelegramAPIError as exc:
        await callback.answer(f"Telegram error: {exc}"[:200], show_alert=True)
        return
    assert result is not None
    await callback.answer(
        f"🎁 {len(result.created)} new, {result.updated} updated gifts. "
        "They are refreshed automatically from now on.",
        show_alert=True,
    )
    await _show_product(callback, services, result.product.id)


@router.callback_query(AdminCB.filter((F.section == "products") & (F.action == "syncpkg")))
async def cb_sync_packages(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    """Stars or Premium: add the standard packages, priced from their Stars cost."""
    category = await services.products.repo.get_category(callback_data.id)
    spec = SPECS.get(category.slug) if category else None
    if spec is None:
        await callback.answer()
        return
    result = await sync_packages(services, spec, actor_id=callback.from_user.id, create=True)
    assert result is not None
    await callback.answer(
        f"{len(result.created)} new packages, {len(result.raised)} prices raised to cover their Stars cost.",
        show_alert=True,
    )
    await _show_product(callback, services, result.product.id)
