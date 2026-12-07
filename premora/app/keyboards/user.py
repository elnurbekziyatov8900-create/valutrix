"""Keyboards for shoppers."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

from app.database.models import Order, OrderStatus, Product, ProductCategory, ProductVariant, SupportTicket
from app.i18n import LANGUAGE_NAMES, Translator
from app.keyboards.callbacks import (
    BuyCB,
    CategoryCB,
    LangCB,
    NavCB,
    OrderCB,
    OrdersListCB,
    ProductCB,
    SupportCB,
    VariantCB,
    WalletCB,
)
from app.utils.text import money, truncate

MENU_KEYS = (
    "menu.premium",
    "menu.stars",
    "menu.gifts",
    "menu.all",
    "menu.orders",
    "menu.wallet",
    "menu.support",
    "menu.about",
)


def main_menu(t: Translator) -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    for key in MENU_KEYS:
        builder.button(text=t(key))
    builder.adjust(2)
    return builder.as_markup(
        resize_keyboard=True, is_persistent=True, input_field_placeholder=t("menu.placeholder")
    )


def home_button(t: Translator) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=t("btn.main_menu"), callback_data=NavCB(action="home").pack())


def nav_row(t: Translator, back: str | None) -> list[InlineKeyboardButton]:
    row = []
    if back:
        row.append(InlineKeyboardButton(text=t("btn.back"), callback_data=back))
    row.append(home_button(t))
    return row


def categories_kb(t: Translator, categories: list[ProductCategory]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for cat in categories:
        builder.button(text=f"{cat.emoji} {cat.name}", callback_data=CategoryCB(category_id=cat.id))
    builder.adjust(1)
    builder.row(home_button(t))
    return builder.as_markup()


def products_kb(t: Translator, products: list[Product], back: str | None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for product in products:
        prices = [v.price for v in product.variants if v.is_active]
        label = product.name + (f" · {money(min(prices))}+" if prices else "")
        builder.button(text=truncate(label, 60), callback_data=ProductCB(product_id=product.id))
    builder.adjust(1)
    builder.row(*nav_row(t, back))
    return builder.as_markup()


def variants_kb(t: Translator, variants: list[ProductVariant], back: str | None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for variant in variants:
        sold_out = "" if variant.in_stock else " · ✖"
        builder.button(
            text=truncate(f"{variant.name} — {money(variant.price)}{sold_out}", 60),
            callback_data=VariantCB(variant_id=variant.id),
        )
    builder.adjust(1 if len(variants) <= 4 else 2)
    builder.row(*nav_row(t, back))
    return builder.as_markup()


def variant_kb(t: Translator, variant: ProductVariant) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("btn.buy_now"), callback_data=BuyCB(variant_id=variant.id))
    builder.row(*nav_row(t, ProductCB(product_id=variant.product_id).pack()))
    return builder.as_markup()


def checkout_kb(
    t: Translator, order: Order, *, balance: int, allow_recipient_change: bool
) -> InlineKeyboardMarkup:
    oid = order.public_id
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text=t("btn.pay_stars", amount=money(order.total_amount)),
            callback_data=OrderCB(action="stars", order_id=oid).pack(),
        )
    )
    if balance >= order.total_amount:
        builder.row(
            InlineKeyboardButton(
                text=t("btn.pay_wallet", balance=money(balance)),
                callback_data=OrderCB(action="wallet", order_id=oid).pack(),
            )
        )
    if order.discount_code_id:
        builder.row(
            InlineKeyboardButton(
                text=t("btn.remove_promo"), callback_data=OrderCB(action="unpromo", order_id=oid).pack()
            )
        )
    else:
        builder.row(
            InlineKeyboardButton(
                text=t("btn.apply_promo"), callback_data=OrderCB(action="promo", order_id=oid).pack()
            )
        )
    if allow_recipient_change:
        if order.recipient_user_id == order.user_id:
            builder.row(
                InlineKeyboardButton(
                    text=t("btn.change_recipient"), callback_data=OrderCB(action="recip", order_id=oid).pack()
                )
            )
        else:
            builder.row(
                InlineKeyboardButton(
                    text=t("btn.recipient_me"), callback_data=OrderCB(action="recipme", order_id=oid).pack()
                )
            )
    builder.row(
        InlineKeyboardButton(
            text=t("btn.cancel_order"), callback_data=OrderCB(action="cancel", order_id=oid).pack()
        )
    )
    builder.row(home_button(t))
    return builder.as_markup()


def cancel_kb(t: Translator, back: str | None = None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("btn.cancel"), callback_data=back or NavCB(action="home").pack())
    return builder.as_markup()


def orders_tabs(t: Translator, active_group: str) -> list[InlineKeyboardButton]:
    row = []
    for group in ("active", "completed", "cancelled"):
        label = t(f"orders.group.{group}")
        if group == active_group:
            label = f"· {label} ·"
        row.append(InlineKeyboardButton(text=label, callback_data=OrdersListCB(group=group).pack()))
    return row


def orders_list_kb(
    t: Translator, orders: list[Order], group: str, page: int, has_next: bool
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(*orders_tabs(t, group))
    for order in orders:
        status_emoji = t(f"status.{order.status.value}").split(" ")[0]
        builder.row(
            InlineKeyboardButton(
                text=truncate(
                    f"{status_emoji} {order.public_id} · {order.item.variant_name} · "
                    f"{money(order.total_amount)}",
                    60,
                ),
                callback_data=OrderCB(action="view", order_id=order.public_id).pack(),
            )
        )
    pager = []
    if page > 0:
        pager.append(
            InlineKeyboardButton(
                text=t("btn.prev"), callback_data=OrdersListCB(group=group, page=page - 1).pack()
            )
        )
    if has_next:
        pager.append(
            InlineKeyboardButton(
                text=t("btn.next"), callback_data=OrdersListCB(group=group, page=page + 1).pack()
            )
        )
    if pager:
        builder.row(*pager)
    builder.row(home_button(t))
    return builder.as_markup()


def order_details_kb(t: Translator, order: Order) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    oid = order.public_id
    if order.status in (OrderStatus.PENDING, OrderStatus.WAITING_FOR_PAYMENT):
        builder.row(
            InlineKeyboardButton(
                text=t("btn.pay_now"), callback_data=OrderCB(action="checkout", order_id=oid).pack()
            )
        )
        builder.row(
            InlineKeyboardButton(
                text=t("btn.cancel_order"), callback_data=OrderCB(action="cancel", order_id=oid).pack()
            )
        )
    builder.row(
        InlineKeyboardButton(
            text=t("btn.order_support"), callback_data=SupportCB(action="order", order_id=oid).pack()
        )
    )
    builder.row(
        InlineKeyboardButton(text=t("btn.refresh"), callback_data=OrderCB(action="view", order_id=oid).pack())
    )
    builder.row(*nav_row(t, OrdersListCB(group="active").pack()))
    return builder.as_markup()


def order_notice_kb(t: Translator, order_public_id: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("btn.open_orders"), callback_data=OrderCB(action="view", order_id=order_public_id))
    builder.button(
        text=t("btn.contact_support"), callback_data=SupportCB(action="order", order_id=order_public_id)
    )
    builder.adjust(1)
    return builder.as_markup()


def wallet_kb(t: Translator) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("btn.topup"), callback_data=WalletCB(action="topup"))
    builder.button(text=t("btn.history"), callback_data=WalletCB(action="history"))
    builder.adjust(2)
    builder.row(home_button(t))
    return builder.as_markup()


def topup_kb(t: Translator, options: list[int]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for amount in options:
        builder.button(text=money(amount), callback_data=WalletCB(action="amount", amount=amount))
    builder.adjust(3)
    builder.row(*nav_row(t, WalletCB(action="home").pack()))
    return builder.as_markup()


def back_kb(t: Translator, back: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[nav_row(t, back)])


def support_home_kb(t: Translator) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("btn.new_ticket"), callback_data=SupportCB(action="new"))
    builder.button(text=t("btn.my_tickets"), callback_data=SupportCB(action="list"))
    builder.adjust(1)
    builder.row(home_button(t))
    return builder.as_markup()


def support_orders_kb(t: Translator, orders: list[Order], *, payment: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for order in orders:
        builder.button(
            text=truncate(f"{order.public_id} · {order.item.variant_name} · {money(order.total_amount)}", 60),
            callback_data=SupportCB(action="order", order_id=order.public_id, payment=payment),
        )
    builder.button(text=t("btn.no_order"), callback_data=SupportCB(action="general", payment=payment))
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text=t("btn.cancel"), callback_data=NavCB(action="home").pack()))
    return builder.as_markup()


def tickets_kb(t: Translator, tickets: list[SupportTicket]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for ticket in tickets:
        status = t(f"ticket.{ticket.status.value}").split(" ")[0]
        builder.button(
            text=truncate(f"{status} #{ticket.id} · {ticket.subject}", 60),
            callback_data=SupportCB(action="view", ticket_id=ticket.id),
        )
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text=t("btn.new_ticket"), callback_data=SupportCB(action="new").pack()))
    builder.row(home_button(t))
    return builder.as_markup()


def ticket_kb(t: Translator, ticket: SupportTicket) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("btn.reply"), callback_data=SupportCB(action="reply", ticket_id=ticket.id))
    if ticket.status.value != "CLOSED":
        builder.button(
            text=t("btn.close_ticket"), callback_data=SupportCB(action="close", ticket_id=ticket.id)
        )
    builder.adjust(1)
    builder.row(*nav_row(t, SupportCB(action="list").pack()))
    return builder.as_markup()


def language_kb(current: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for code, name in LANGUAGE_NAMES.items():
        builder.button(text=("✅ " if code == current else "") + name, callback_data=LangCB(code=code))
    builder.adjust(1)
    return builder.as_markup()


def about_kb(t: Translator) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("btn.language"), callback_data=NavCB(action="lang"))
    builder.button(text=t("btn.contact_support"), callback_data=SupportCB(action="new"))
    builder.adjust(1)
    return builder.as_markup()
