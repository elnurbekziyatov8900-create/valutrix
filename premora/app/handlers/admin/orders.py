from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.database.models import Order, OrderStatus
from app.handlers.common import show
from app.i18n import Translator
from app.keyboards.admin import btn, cancel_kb, cb, confirm_kb, home_row, order_admin_kb, rows
from app.keyboards.callbacks import AdminCB
from app.keyboards.user import order_notice_kb
from app.services.container import Services
from app.states import AdminStates
from app.utils.text import esc, fmt_dt, money, truncate

router = Router(name="admin.orders")

FILTERS: dict[str, tuple[str, frozenset[OrderStatus] | None]] = {
    "action": ("🛎 Needs action", frozenset({OrderStatus.PAID, OrderStatus.PROCESSING, OrderStatus.FAILED})),
    "waiting": ("⏳ Awaiting payment", frozenset({OrderStatus.PENDING, OrderStatus.WAITING_FOR_PAYMENT})),
    "delivered": ("✅ Delivered", frozenset({OrderStatus.DELIVERED})),
    "refunded": ("↩️ Refunded", frozenset({OrderStatus.REFUNDED})),
    "cancelled": ("❌ Cancelled", frozenset({OrderStatus.CANCELLED})),
    "all": ("📋 All", None),
}
PAGE = 8


async def order_card(services: Services, order: Order) -> str:
    item = order.item
    user = await services.users.get(order.user_id)
    payment = await services.payments.payments.get_succeeded_for_order(order.id)
    lines = [
        f"🧾 <b>Order</b> <code>{order.public_id}</code> · <b>{order.status.value}</b>",
        "━━━━━━━━━━━━━━━━━━",
        f"🛍 {esc(item.product_name)} — {esc(item.variant_name)} (qty {item.quantity})",
        f"🚚 Delivery: {item.delivery_method.value}",
        f"👤 Buyer: {esc(user.display_name)} (<code>{user.user_id}</code>)",
        f"🎯 Recipient: {esc('@' + order.recipient_username if order.recipient_username else '—')}"
        f" (id {order.recipient_user_id or '—'})",
        f"💰 Total: {money(order.total_amount)}"
        + (
            f" (subtotal {money(order.subtotal_amount)}, −{money(order.discount_amount)})"
            if order.discount_amount
            else ""
        ),
        f"💳 Method: {order.payment_method.value if order.payment_method else '—'}",
    ]
    if payment is not None:
        lines.append(f"🧾 Payment: <code>{payment.public_id}</code>")
        if payment.telegram_payment_charge_id:
            lines.append(f"🔐 Charge: <code>{esc(payment.telegram_payment_charge_id)}</code>")
    lines += [
        f"🕒 Created: {fmt_dt(order.created_at)}",
        f"✅ Paid: {fmt_dt(order.paid_at)}",
        f"🚚 Delivered: {fmt_dt(order.delivered_at)}",
        f"🔁 Fulfillment attempts: {order.fulfillment_attempts}",
    ]
    if order.fulfillment_error:
        lines.append(f"❗ Error: {esc(truncate(order.fulfillment_error, 300))}")
    if order.internal_note:
        lines.append(f"📝 Notes:\n<i>{esc(truncate(order.internal_note, 800))}</i>")
    return "\n".join(lines)


async def _view(event: CallbackQuery | Message, services: Services, order_id: int) -> None:
    order = await services.orders.orders.get(order_id)
    if order is None:
        await show(event, "Order not found.", rows(home_row(cb("orders"))))
        return
    await show(event, await order_card(services, order), order_admin_kb(order))


@router.callback_query(AdminCB.filter((F.section == "orders") & (F.action == "")))
async def cb_orders(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    buttons = [[btn(label, "orders", "list", extra=key)] for key, (label, _) in FILTERS.items()]
    buttons.append([btn("🔎 Search by order ID / user ID", "orders", "search")])
    await show(callback, "📦 <b>Orders</b>\n\nChoose a filter:", rows(*buttons, home_row()))


@router.callback_query(AdminCB.filter((F.section == "orders") & (F.action == "list")))
async def cb_list(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    label, statuses = FILTERS.get(callback_data.extra, FILTERS["all"])
    page = max(0, callback_data.page)
    orders = await services.orders.admin_list(statuses, page=page, page_size=PAGE)
    has_next = len(orders) > PAGE
    buttons = [
        [
            btn(
                truncate(
                    f"{o.public_id} · {o.status.value} · {o.item.variant_name} · {money(o.total_amount)}", 60
                ),
                "orders",
                "view",
                o.id,
            )
        ]
        for o in orders[:PAGE]
    ]
    pager = []
    if page:
        pager.append(btn("◀️", "orders", "list", page=page - 1, extra=callback_data.extra))
    if has_next:
        pager.append(btn("▶️", "orders", "list", page=page + 1, extra=callback_data.extra))
    text = f"📦 <b>{label}</b> · page {page + 1}" + ("" if orders else "\n\nNothing here.")
    await show(callback, text, rows(*buttons, pager, home_row(cb("orders"))))


@router.callback_query(AdminCB.filter((F.section == "orders") & (F.action == "search")))
async def cb_search(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.order_search)
    await show(
        callback,
        "🔎 Send an order ID (e.g. <code>PRM-ABC2345</code>) or a Telegram user ID.",
        cancel_kb(cb("orders")),
    )


@router.message(AdminStates.order_search, F.text)
async def order_search(message: Message, state: FSMContext, services: Services) -> None:
    query = (message.text or "").strip()
    if query.isdigit():
        await state.clear()
        orders = await services.orders.orders.list_for_user(int(query), None, limit=15)
        buttons = [
            [
                btn(
                    truncate(f"{o.public_id} · {o.status.value} · {money(o.total_amount)}", 60),
                    "orders",
                    "view",
                    o.id,
                )
            ]
            for o in orders
        ]
        await message.answer(
            f"📦 Orders of <code>{query}</code>: {len(orders)}",
            reply_markup=rows(*buttons, home_row(cb("orders"))),
        )
        return
    order = await services.orders.orders.get_by_public_id(query[:16])
    if order is None:
        await message.answer("🔍 Order not found. Try again.", reply_markup=cancel_kb(cb("orders")))
        return
    await state.clear()
    await _view(message, services, order.id)


@router.callback_query(AdminCB.filter((F.section == "orders") & (F.action == "view")))
async def cb_view(
    callback: CallbackQuery, callback_data: AdminCB, state: FSMContext, services: Services
) -> None:
    await state.clear()
    await _view(callback, services, callback_data.id)


async def _notify_customer(services: Services, order: Order, key: str, **params: object) -> None:
    customer = await services.users.get(order.user_id)
    t = Translator(customer.language_code)
    await services.ctx.notifier.to_user(
        customer.user_id,
        t(key, order_id=order.public_id, **params),
        order_notice_kb(t, order.public_id, services.ctx.settings.webapp_url),
    )


@router.callback_query(AdminCB.filter((F.section == "orders") & (F.action == "delivered")))
async def cb_delivered(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    order = await services.orders.orders.get(callback_data.id)
    if order is None:
        return
    order = await services.fulfillment.mark_delivered(order.public_id, actor_id=callback.from_user.id)
    await _notify_customer(
        services,
        order,
        "fulfillment.delivered",
        product=esc(order.item.product_name),
        variant=esc(order.item.variant_name),
    )
    await callback.answer("✅ Marked as delivered, customer notified.")
    await _view(callback, services, order.id)


@router.callback_query(AdminCB.filter((F.section == "orders") & (F.action == "failed")))
async def cb_failed(callback: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    await state.set_state(AdminStates.order_fail_reason)
    await state.update_data(order_id=callback_data.id)
    await show(
        callback,
        "⚠️ Send the failure reason (internal, not shown to the customer).",
        cancel_kb(cb("orders", "view", callback_data.id)),
    )


@router.message(AdminStates.order_fail_reason, F.text)
async def fail_reason(message: Message, state: FSMContext, services: Services) -> None:
    data = await state.get_data()
    await state.clear()
    order = await services.orders.orders.get(int(data["order_id"]))
    if order is None:
        return
    assert message.from_user
    order = await services.fulfillment.mark_failed(
        order.public_id, message.text or "", actor_id=message.from_user.id
    )
    await _notify_customer(services, order, "fulfillment.failed")
    await _view(message, services, order.id)


@router.callback_query(AdminCB.filter((F.section == "orders") & (F.action == "retry")))
async def cb_retry(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    order = await services.orders.orders.get(callback_data.id)
    if order is None:
        return
    customer = await services.users.get(order.user_id)
    auto = bool(await services.config.get("auto_fulfillment"))
    status = await services.checkout.run_fulfillment(order, customer, auto_enabled=auto)
    await callback.answer(f"Fulfillment result: {status.value if status else 'skipped'}", show_alert=True)
    await _view(callback, services, order.id)


@router.callback_query(AdminCB.filter((F.section == "orders") & (F.action == "refund")))
async def cb_refund(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    order = await services.orders.orders.get(callback_data.id)
    if order is None:
        return
    text = (
        f"💸 Refund <b>{money(order.total_amount)}</b> for order <code>{order.public_id}</code>?\n\n"
        "Telegram Stars payments are returned to the customer's Stars balance; wallet payments go back "
        "to their PREMORA wallet. This cannot be undone."
    )
    await show(
        callback,
        text,
        confirm_kb(
            cb("orders", "refund_yes", order.id), cb("orders", "view", order.id), yes_text="💸 Refund"
        ),
    )


@router.callback_query(AdminCB.filter((F.section == "orders") & (F.action == "refund_yes")))
async def cb_refund_yes(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    order = await services.orders.orders.get(callback_data.id)
    if order is None:
        return
    order = await services.payments.refund_order(order.public_id, actor_id=callback.from_user.id)
    await _notify_customer(services, order, "order.refunded_notice", amount=money(order.total_amount))
    await callback.answer("↩️ Refunded.", show_alert=True)
    await _view(callback, services, order.id)


@router.callback_query(AdminCB.filter((F.section == "orders") & (F.action == "note")))
async def cb_note(callback: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    await state.set_state(AdminStates.order_note)
    await state.update_data(order_id=callback_data.id)
    await show(
        callback,
        "📝 Send the internal note for this order.",
        cancel_kb(cb("orders", "view", callback_data.id)),
    )


@router.message(AdminStates.order_note, F.text)
async def note_input(message: Message, state: FSMContext, services: Services) -> None:
    data = await state.get_data()
    await state.clear()
    order = await services.orders.orders.get(int(data["order_id"]))
    if order is None:
        return
    assert message.from_user
    await services.orders.add_note(order.public_id, message.text or "", actor_id=message.from_user.id)
    await _view(message, services, order.id)
