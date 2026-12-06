from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.database.models import TicketStatus
from app.handlers.common import show
from app.i18n import Translator
from app.keyboards.admin import btn, cancel_kb, cb, home_row, rows
from app.keyboards.callbacks import AdminCB
from app.keyboards.user import ticket_kb
from app.services.container import Services
from app.states import AdminStates
from app.utils.text import esc, fmt_dt, truncate

router = Router(name="admin.tickets")

FILTERS = {
    "open": ("🟡 Open & in progress", (TicketStatus.OPEN, TicketStatus.IN_PROGRESS)),
    "resolved": ("🟢 Resolved", (TicketStatus.RESOLVED,)),
    "closed": ("⚪ Closed", (TicketStatus.CLOSED,)),
}


@router.callback_query(AdminCB.filter((F.section == "tickets") & (F.action == "")))
async def cb_tickets(
    callback: CallbackQuery, callback_data: AdminCB, state: FSMContext, services: Services
) -> None:
    await state.clear()
    key = callback_data.extra if callback_data.extra in FILTERS else "open"
    label, statuses = FILTERS[key]
    page = max(0, callback_data.page)
    tickets = await services.support.list_for_admin(statuses, page)
    buttons = [
        [
            btn(
                truncate(
                    f"#{tk.id} · {tk.status.value} · {'💳 ' if tk.is_payment_issue else ''}{tk.subject}", 60
                ),
                "tickets",
                "view",
                tk.id,
            )
        ]
        for tk in tickets[:8]
    ]
    tabs = [
        btn(("· " if k == key else "") + v[0].split(" ")[0], "tickets", extra=k) for k, v in FILTERS.items()
    ]
    pager = []
    if page:
        pager.append(btn("◀️", "tickets", page=page - 1, extra=key))
    if len(tickets) > 8:
        pager.append(btn("▶️", "tickets", page=page + 1, extra=key))
    text = f"🎫 <b>Support tickets</b> — {label}" + ("" if tickets else "\n\nNo tickets here 🎉")
    await show(callback, text, rows(tabs, *buttons, pager, home_row()))


async def _show_ticket(event: CallbackQuery | Message, services: Services, ticket_id: int) -> None:
    ticket = await services.support.get(ticket_id)
    user = await services.users.get(ticket.user_id)
    messages = await services.support.recent_messages(ticket.id, limit=10)
    order_line = "—"
    if ticket.order_id:
        order = await services.orders.orders.get(ticket.order_id)
        order_line = f"<code>{order.public_id}</code> ({order.status.value})" if order else "—"
    lines = [
        f"🎫 <b>Ticket #{ticket.id}</b> · {ticket.status.value}"
        + (" · 💳 payment" if ticket.is_payment_issue else ""),
        f"👤 {esc(user.display_name)} (<code>{user.user_id}</code>) · {user.language_code}",
        f"📦 Order: {order_line}",
        "━━━━━━━━━━━━━━━━━━",
    ]
    for m in messages:
        who = "👤" if m.sender_type.value == "USER" else "🎧"
        attach = f" 📎 {m.file_type}" if m.file_id else ""
        lines.append(f"{who} <i>{fmt_dt(m.created_at)}</i>{attach}\n{esc(truncate(m.text or '', 500))}")
    buttons = [
        [btn("✍️ Reply", "tickets", "reply", ticket.id), btn("📎 Attachments", "tickets", "files", ticket.id)],
        [
            btn(s.value.replace("_", " ").title(), "tickets", "status", ticket.id, extra=s.value)
            for s in TicketStatus
            if s is not ticket.status
        ],
        [btn("👤 Customer", "users", "view", user.user_id)],
    ]
    if ticket.order_id:
        buttons.append([btn("📦 Open order", "orders", "view", ticket.order_id)])
    await show(event, truncate("\n".join(lines), 4000), rows(*buttons, home_row(cb("tickets"))))


@router.callback_query(AdminCB.filter((F.section == "tickets") & (F.action == "view")))
async def cb_view(
    callback: CallbackQuery, callback_data: AdminCB, state: FSMContext, services: Services
) -> None:
    await state.clear()
    await _show_ticket(callback, services, callback_data.id)


@router.callback_query(AdminCB.filter((F.section == "tickets") & (F.action == "files")))
async def cb_files(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    messages = await services.support.recent_messages(callback_data.id, limit=50)
    files = [m for m in messages if m.file_id]
    await callback.answer(f"{len(files)} attachment(s)")
    assert callback.message is not None
    for m in files[-10:]:
        caption = f"#{callback_data.id} · {fmt_dt(m.created_at)}"
        if m.file_type == "photo":
            await callback.message.answer_photo(m.file_id or "", caption=caption)
        else:
            await callback.message.answer_document(m.file_id or "", caption=caption)


@router.callback_query(AdminCB.filter((F.section == "tickets") & (F.action == "reply")))
async def cb_reply(callback: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    await state.set_state(AdminStates.ticket_reply)
    await state.update_data(ticket_id=callback_data.id)
    await show(
        callback,
        f"✍️ Send your reply to ticket #{callback_data.id}. It will be delivered to the customer.",
        cancel_kb(cb("tickets", "view", callback_data.id)),
    )


@router.message(AdminStates.ticket_reply, F.text)
async def reply_input(message: Message, state: FSMContext, services: Services) -> None:
    ticket_id = int((await state.get_data())["ticket_id"])
    assert message.from_user
    ticket = await services.support.add_admin_reply(ticket_id, message.from_user.id, message.text or "")
    await state.clear()
    customer = await services.users.get(ticket.user_id)
    t = Translator(customer.language_code)
    delivered = await services.ctx.notifier.to_user(
        customer.user_id,
        t("support.admin_reply", ticket_id=ticket.id, text=esc(message.text or "")),
        ticket_kb(t, ticket),
    )
    await message.answer("✅ Reply sent." if delivered else "⚠️ Saved, but the customer could not be reached.")
    await _show_ticket(message, services, ticket.id)


@router.callback_query(AdminCB.filter((F.section == "tickets") & (F.action == "status")))
async def cb_status(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    try:
        status = TicketStatus(callback_data.extra)
    except ValueError:
        await callback.answer("Unknown status", show_alert=True)
        return
    ticket = await services.support.set_status(callback_data.id, status, actor_id=callback.from_user.id)
    customer = await services.users.get(ticket.user_id)
    t = Translator(customer.language_code)
    await services.ctx.notifier.to_user(
        customer.user_id,
        t("support.status_changed", ticket_id=ticket.id, status=t(f"ticket.{status.value}")),
        ticket_kb(t, ticket),
    )
    await _show_ticket(callback, services, ticket.id)
