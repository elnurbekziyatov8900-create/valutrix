from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.database.models import ActorType, SupportTicket, TicketStatus, User
from app.filters import MenuButton, NotMenu
from app.handlers.common import show
from app.handlers.views import ticket_view
from app.i18n import Translator
from app.keyboards import admin as akb
from app.keyboards.callbacks import NavCB, SupportCB
from app.keyboards.user import cancel_kb, support_home_kb, support_orders_kb, tickets_kb
from app.services.container import Services
from app.states import SupportStates
from app.utils.text import esc, truncate

router = Router(name="support")
router.message.filter(F.chat.type == "private")


def _extract(message: Message) -> tuple[str | None, str | None, str | None]:
    """(text, file_id, file_type) of a user message."""
    if message.photo:
        return message.caption, message.photo[-1].file_id, "photo"
    if message.document:
        return message.caption, message.document.file_id, "document"
    return message.text, None, None


async def send_support_home(
    event: Message | CallbackQuery, services: Services, t: Translator, key: str
) -> None:
    text = t(key)
    username = await services.config.get("support_username")
    if username:
        text += t("support.contact_direct", username=esc(username))
    await show(event, text, support_home_kb(t))


@router.message(Command("support"))
@router.message(MenuButton("menu.support"))
async def menu_support(message: Message, state: FSMContext, services: Services, t: Translator) -> None:
    await state.clear()
    await send_support_home(message, services, t, "support.title")


@router.callback_query(NavCB.filter(F.action == "support"))
async def cbsend_support_home(
    callback: CallbackQuery, state: FSMContext, services: Services, t: Translator
) -> None:
    await state.clear()
    await send_support_home(callback, services, t, "support.title")


@router.message(Command("paysupport"))
async def cmd_paysupport(
    message: Message, state: FSMContext, services: Services, user: User, t: Translator
) -> None:
    await state.clear()
    orders = await services.orders.list_recent_for_user(user.user_id, limit=6)
    await message.answer(t("support.paysupport"), reply_markup=support_orders_kb(t, orders, payment=True))


@router.callback_query(SupportCB.filter(F.action == "new"))
async def cb_new(
    callback: CallbackQuery, state: FSMContext, services: Services, user: User, t: Translator
) -> None:
    orders = await services.orders.list_recent_for_user(user.user_id, limit=6)
    if not orders:
        await _ask_description(callback, state, t, order_id=None, payment=False)
        return
    await show(callback, t("support.choose_order"), support_orders_kb(t, orders, payment=False))


async def _ask_description(
    event: CallbackQuery, state: FSMContext, t: Translator, *, order_id: str | None, payment: bool
) -> None:
    await state.set_state(SupportStates.describe)
    await state.update_data(order_id=order_id, payment=payment)
    await show(event, t("support.describe"), cancel_kb(t, NavCB(action="home").pack()))


@router.callback_query(SupportCB.filter(F.action == "order"))
async def cb_order(
    callback: CallbackQuery,
    callback_data: SupportCB,
    state: FSMContext,
    services: Services,
    user: User,
    t: Translator,
) -> None:
    order = await services.orders.get_user_order(callback_data.order_id, user.user_id)
    await _ask_description(callback, state, t, order_id=order.public_id, payment=callback_data.payment)


@router.callback_query(SupportCB.filter(F.action == "general"))
async def cb_general(
    callback: CallbackQuery, callback_data: SupportCB, state: FSMContext, t: Translator
) -> None:
    await _ask_description(callback, state, t, order_id=None, payment=callback_data.payment)


async def _alert_admins(
    services: Services,
    ticket: SupportTicket,
    user: User,
    message: Message,
    *,
    new: bool,
    order_id: str | None,
) -> None:
    text, file_id, _ = _extract(message)
    header = "🎫 <b>New support request</b>" if new else "💬 <b>New message in request</b>"
    if ticket.is_payment_issue:
        header += " · 💳 payment"
    body = (
        f"{header} <b>#{ticket.id}</b>\n"
        f"👤 {esc(user.display_name)} (<code>{user.user_id}</code>)\n"
        f"📦 Order: {order_id or '—'}\n\n"
        f"{esc(truncate(text or '', 1500)) or '📎 attachment'}"
    )
    markup = akb.rows(
        [akb.btn("✍️ Reply", "tickets", "reply", ticket.id), akb.btn("🔎 Open", "tickets", "view", ticket.id)],
        [
            akb.btn("🔵 In progress", "tickets", "status", ticket.id, extra=TicketStatus.IN_PROGRESS.value),
            akb.btn("🟢 Resolved", "tickets", "status", ticket.id, extra=TicketStatus.RESOLVED.value),
        ],
    )
    notifier = services.ctx.notifier
    await notifier.to_admins(body, markup)
    if file_id:
        await notifier.copy_to_admins(message.chat.id, message.message_id)


@router.message(SupportStates.describe, NotMenu())
async def describe_input(
    message: Message, state: FSMContext, services: Services, user: User, t: Translator
) -> None:
    text, file_id, file_type = _extract(message)
    if not text and not file_id:
        await message.answer(t("support.unsupported"))
        return
    data = await state.get_data()
    order_id = data.get("order_id")
    ticket = await services.support.open_ticket(
        user_id=user.user_id,
        order_public_id=order_id,
        text=text,
        file_id=file_id,
        file_type=file_type,
        is_payment_issue=bool(data.get("payment")),
    )
    await state.clear()
    await message.answer(t("support.created", ticket_id=ticket.id), reply_markup=support_home_kb(t))
    await _alert_admins(services, ticket, user, message, new=True, order_id=order_id)


@router.callback_query(SupportCB.filter(F.action == "list"))
async def cb_list(
    callback: CallbackQuery, state: FSMContext, services: Services, user: User, t: Translator
) -> None:
    await state.clear()
    tickets = await services.support.list_user_tickets(user.user_id)
    text = t("support.my_tickets") if tickets else t("support.no_tickets")
    await show(callback, text, tickets_kb(t, tickets))


async def _ticket_screen(
    event: CallbackQuery | Message, services: Services, ticket: SupportTicket, t: Translator
) -> None:
    messages = await services.support.recent_messages(ticket.id)
    order_public_id = None
    if ticket.order_id:
        order = await services.orders.orders.get(ticket.order_id)
        order_public_id = order.public_id if order else None
    text, markup = ticket_view(t, ticket, messages, order_public_id)
    await show(event, text, markup)


@router.callback_query(SupportCB.filter(F.action == "view"))
async def cb_view(
    callback: CallbackQuery,
    callback_data: SupportCB,
    state: FSMContext,
    services: Services,
    user: User,
    t: Translator,
) -> None:
    await state.clear()
    ticket = await services.support.get_user_ticket(callback_data.ticket_id, user.user_id)
    await _ticket_screen(callback, services, ticket, t)


@router.callback_query(SupportCB.filter(F.action == "reply"))
async def cb_reply(
    callback: CallbackQuery,
    callback_data: SupportCB,
    state: FSMContext,
    services: Services,
    user: User,
    t: Translator,
) -> None:
    ticket = await services.support.get_user_ticket(callback_data.ticket_id, user.user_id)
    await state.set_state(SupportStates.reply)
    await state.update_data(ticket_id=ticket.id)
    await show(
        callback, t("support.describe"), cancel_kb(t, SupportCB(action="view", ticket_id=ticket.id).pack())
    )


@router.message(SupportStates.reply, NotMenu())
async def reply_input(
    message: Message, state: FSMContext, services: Services, user: User, t: Translator
) -> None:
    text, file_id, file_type = _extract(message)
    if not text and not file_id:
        await message.answer(t("support.unsupported"))
        return
    data = await state.get_data()
    ticket = await services.support.add_user_message(
        int(data.get("ticket_id", 0)), user.user_id, text, file_id, file_type
    )
    await state.clear()
    await message.answer(t("support.message_added", ticket_id=ticket.id))
    order_id = None
    if ticket.order_id:
        order = await services.orders.orders.get(ticket.order_id)
        order_id = order.public_id if order else None
    await _alert_admins(services, ticket, user, message, new=False, order_id=order_id)


@router.callback_query(SupportCB.filter(F.action == "close"))
async def cb_close(
    callback: CallbackQuery, callback_data: SupportCB, services: Services, user: User, t: Translator
) -> None:
    ticket = await services.support.set_status(
        callback_data.ticket_id,
        TicketStatus.CLOSED,
        actor_id=user.user_id,
        actor_type=ActorType.USER,
        user_id=user.user_id,
    )
    tickets = await services.support.list_user_tickets(user.user_id)
    await show(callback, t("support.closed", ticket_id=ticket.id), tickets_kb(t, tickets))
