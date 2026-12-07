"""Keyboards for the administrator panel (English only)."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.database.models import Order, OrderStatus
from app.keyboards.callbacks import AdminCB

SECTIONS = [
    ("📊 Statistics", "stats"),
    ("👥 Users", "users"),
    ("🛍 Products", "products"),
    ("📦 Orders", "orders"),
    ("💵 Top-ups", "topups"),
    ("💳 Transactions", "tx"),
    ("📢 Advertisements", "ads"),
    ("🔗 Referral Sources", "refs"),
    ("🎟 Discounts", "disc"),
    ("🎫 Support Tickets", "tickets"),
    ("⚙️ Settings", "settings"),
]


def cb(section: str, action: str = "", id: int = 0, page: int = 0, extra: str = "") -> str:
    return AdminCB(section=section, action=action, id=id, page=page, extra=extra).pack()


def btn(
    text: str, section: str, action: str = "", id: int = 0, page: int = 0, extra: str = ""
) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=cb(section, action, id, page, extra))


def home_row(back: str | None = None) -> list[InlineKeyboardButton]:
    row = []
    if back:
        row.append(InlineKeyboardButton(text="🔙 Back", callback_data=back))
    row.append(btn("🏠 Admin", "home"))
    return row


def dashboard_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for text, section in SECTIONS:
        builder.button(text=text, callback_data=AdminCB(section=section))
    builder.adjust(2)
    return builder.as_markup()


def rows(*rows_: list[InlineKeyboardButton]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[r for r in rows_ if r])


def cancel_kb(back: str | None = None) -> InlineKeyboardMarkup:
    return rows([InlineKeyboardButton(text="✖️ Cancel", callback_data=back or cb("home"))])


def topup_review_kb(payment_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [btn("✅ Tasdiqlash", "topups", "ok", payment_id)],
            [
                btn("✏️ Boshqa summa", "topups", "amt", payment_id),
                btn("❌ Rad etish", "topups", "no", payment_id),
            ],
        ]
    )


def order_admin_kb(order: Order, back: str | None = None) -> InlineKeyboardMarkup:
    oid = order.id
    actions: list[list[InlineKeyboardButton]] = []
    if order.status in (OrderStatus.PAID, OrderStatus.PROCESSING, OrderStatus.FAILED):
        actions.append(
            [
                btn("✅ Mark delivered", "orders", "delivered", oid),
                btn("⚠️ Mark failed", "orders", "failed", oid),
            ]
        )
    if order.status in (OrderStatus.PAID, OrderStatus.FAILED):
        actions.append([btn("🔁 Retry auto-delivery", "orders", "retry", oid)])
    if order.status in (OrderStatus.PAID, OrderStatus.PROCESSING, OrderStatus.FAILED, OrderStatus.DELIVERED):
        actions.append([btn("💸 Refund", "orders", "refund", oid)])
    actions.append(
        [btn("📝 Add note", "orders", "note", oid), btn("👤 Customer", "users", "view", order.user_id)]
    )
    actions.append([btn("🔄 Refresh", "orders", "view", oid)])
    actions.append(home_row(back or cb("orders")))
    return rows(*actions)


def confirm_kb(
    yes: str, no: str, yes_text: str = "✅ Confirm", no_text: str = "✖️ Cancel"
) -> InlineKeyboardMarkup:
    return rows(
        [
            InlineKeyboardButton(text=yes_text, callback_data=yes),
            InlineKeyboardButton(text=no_text, callback_data=no),
        ]
    )
