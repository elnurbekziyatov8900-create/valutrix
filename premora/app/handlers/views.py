"""Pure presenters: build (text, keyboard) for each screen. No I/O here."""

from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup

from app.database.models import (
    DeliveryMethod,
    Order,
    Product,
    ProductCategory,
    ProductVariant,
    SupportMessage,
    SupportTicket,
    Transaction,
    User,
)
from app.i18n import Translator
from app.keyboards import user as kb
from app.keyboards.callbacks import CategoryCB, NavCB
from app.utils.text import esc, fmt_dt, stars, truncate


def delivery_label(t: Translator, method: DeliveryMethod, auto_enabled: bool) -> str:
    return (
        t("delivery.auto") if auto_enabled and method is not DeliveryMethod.MANUAL else t("delivery.manual")
    )


def product_card(
    t: Translator, product: Product, variants: list[ProductVariant], *, auto_enabled: bool, back: str | None
) -> tuple[str, InlineKeyboardMarkup]:
    text = t(
        "product.card",
        emoji=product.category.emoji,
        name=esc(product.name),
        description=esc(product.description) or "",
        delivery=delivery_label(t, product.delivery_method, auto_enabled),
        min_price=stars(min(v.price for v in variants)),
    )
    text += "\n\n" + t("catalog.choose_package")
    return truncate(text, 1000), kb.variants_kb(t, variants, back)


def variant_card(
    t: Translator, variant: ProductVariant, *, auto_enabled: bool
) -> tuple[str, InlineKeyboardMarkup]:
    product = variant.product
    text = t(
        "variant.card",
        product=esc(product.name),
        variant=esc(variant.name),
        quantity=f"{variant.quantity:,}".replace(",", " "),
        price=stars(variant.price),
        delivery=delivery_label(t, product.delivery_method, auto_enabled),
    )
    if variant.stock is not None and variant.stock <= 10:
        text += "\n" + t("stock.left", stock=variant.stock)
    return text, kb.variant_kb(t, variant)


def recipient_label(t: Translator, order: Order, user: User) -> str:
    if order.recipient_user_id == user.user_id:
        return t("checkout.recipient_me", name=esc(user.display_name))
    return esc(f"@{order.recipient_username}" if order.recipient_username else "—")


def checkout_view(
    t: Translator, order: Order, user: User, *, expiry_minutes: int, discount_code: str | None
) -> tuple[str, InlineKeyboardMarkup]:
    item = order.item
    discount_line = ""
    if order.discount_amount:
        discount_line = t(
            "checkout.discount_line",
            code=esc(discount_code or ""),
            discount=stars(order.discount_amount),
            subtotal=stars(order.subtotal_amount),
        )
    text = t(
        "checkout.title",
        order_id=order.public_id,
        product=esc(item.product_name),
        variant=esc(item.variant_name),
        quantity=f"{item.quantity:,}".replace(",", " "),
        recipient=recipient_label(t, order, user),
        discount_line=discount_line,
        total=stars(order.total_amount),
        minutes=expiry_minutes,
    )
    markup = kb.checkout_kb(t, order, balance=user.balance, allow_recipient_change=True)
    return text, markup


def order_details_view(t: Translator, order: Order, user: User) -> tuple[str, InlineKeyboardMarkup]:
    item = order.item
    discount = f" (−{stars(order.discount_amount)})" if order.discount_amount else ""
    text = t(
        "order.details",
        order_id=order.public_id,
        product=esc(item.product_name),
        variant=esc(item.variant_name),
        quantity=f"{item.quantity:,}".replace(",", " "),
        recipient=recipient_label(t, order, user),
        total=stars(order.total_amount),
        discount=discount,
        method=t(f"method.{order.payment_method.value}")
        if order.payment_method and order.paid_at
        else t("method.none"),
        status=t(f"status.{order.status.value}"),
        created=fmt_dt(order.created_at),
        paid=fmt_dt(order.paid_at),
        delivered=fmt_dt(order.delivered_at),
    )
    return text, kb.order_details_kb(t, order)


def orders_list_view(
    t: Translator, orders: list[Order], group: str, page: int, page_size: int
) -> tuple[str, InlineKeyboardMarkup]:
    has_next = len(orders) > page_size
    orders = orders[:page_size]
    text = t("orders.title", group=t(f"orders.group.{group}"))
    if not orders:
        text += "\n\n" + t("orders.empty")
    return text, kb.orders_list_kb(t, orders, group, page, has_next)


def wallet_view(t: Translator, user: User) -> tuple[str, InlineKeyboardMarkup]:
    text = t(
        "wallet.title", balance=stars(user.balance), orders=user.total_orders, spent=stars(user.total_spent)
    )
    return text, kb.wallet_kb(t)


def wallet_history_text(t: Translator, transactions: list[Transaction]) -> str:
    lines = [t("wallet.history_title"), ""]
    if not transactions:
        lines.append(t("wallet.history_empty"))
    for tx in transactions:
        sign = "+" if tx.wallet_delta > 0 else ("−" if tx.wallet_delta < 0 else "")
        lines.append(
            f"{t(f'tx.{tx.type.value}')} · <b>{sign}{stars(tx.amount)}</b>\n<i>{fmt_dt(tx.created_at)}</i>"
        )
    return "\n".join(lines)


def ticket_view(
    t: Translator, ticket: SupportTicket, messages: list[SupportMessage], order_public_id: str | None
) -> tuple[str, InlineKeyboardMarkup]:
    parts = []
    for msg in messages:
        who = t("support.you") if msg.sender_type.value == "USER" else t("support.team")
        body = esc(truncate(msg.text or "", 400)) if msg.text else ""
        attachment = " 📎" if msg.file_id else ""
        parts.append(f"<b>{who}</b> · <i>{fmt_dt(msg.created_at)}</i>{attachment}\n{body}")
    text = t(
        "support.ticket_view",
        ticket_id=ticket.id,
        status=t(f"ticket.{ticket.status.value}"),
        order=order_public_id or "—",
        messages="\n\n".join(parts),
    )
    return truncate(text, 4000), kb.ticket_kb(t, ticket)


def category_back(category: ProductCategory | None) -> str:
    return CategoryCB(category_id=category.id).pack() if category else NavCB(action="all").pack()
