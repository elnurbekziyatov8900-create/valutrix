"""Keyboards for shoppers. The shop itself is the Mini App; the bot keeps home, support and language."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.database.models import Order, SupportTicket
from app.i18n import LANGUAGE_NAMES, Translator
from app.keyboards.callbacks import LangCB, NavCB, SupportCB
from app.utils.text import money, truncate


def shop_kb(t: Translator, webapp_url: str | None) -> InlineKeyboardMarkup:
    """The home screen: open the Mini App shop, plus help and language."""
    rows: list[list[InlineKeyboardButton]] = []
    if webapp_url:
        rows.append([InlineKeyboardButton(text=t("start.open_shop"), web_app=WebAppInfo(url=webapp_url))])
    rows.append(
        [
            InlineKeyboardButton(text=t("btn.help"), callback_data=NavCB(action="support").pack()),
            InlineKeyboardButton(text=t("btn.language"), callback_data=NavCB(action="lang").pack()),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def home_button(t: Translator) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=t("btn.main_menu"), callback_data=NavCB(action="home").pack())


def nav_row(t: Translator, back: str | None) -> list[InlineKeyboardButton]:
    row = []
    if back:
        row.append(InlineKeyboardButton(text=t("btn.back"), callback_data=back))
    row.append(home_button(t))
    return row


def cancel_kb(t: Translator, back: str | None = None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("btn.cancel"), callback_data=back or NavCB(action="home").pack())
    return builder.as_markup()


def order_notice_kb(t: Translator, order_public_id: str, webapp_url: str | None) -> InlineKeyboardMarkup:
    """Buttons under an order notification: open the order in the Mini App, or contact support."""
    builder = InlineKeyboardBuilder()
    if webapp_url:
        builder.button(
            text=t("btn.open_order"), web_app=WebAppInfo(url=f"{webapp_url}#/orders/{order_public_id}")
        )
    builder.button(
        text=t("btn.contact_support"), callback_data=SupportCB(action="order", order_id=order_public_id)
    )
    builder.adjust(1)
    return builder.as_markup()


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
