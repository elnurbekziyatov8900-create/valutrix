from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.database.models import User
from app.database.models.enums import OPEN_ORDER_STATUSES
from app.filters import MenuButton, NotMenu
from app.handlers.common import show
from app.handlers.screens import render_checkout
from app.handlers.views import order_details_view, orders_list_view
from app.i18n import Translator
from app.keyboards.callbacks import OrderCB, OrdersListCB
from app.keyboards.user import cancel_kb
from app.services.container import Services
from app.services.errors import NotFoundError
from app.services.order_service import OrderGroup
from app.states import CheckoutStates
from app.utils.text import stars

router = Router(name="orders")
router.message.filter(F.chat.type == "private")
PAGE_SIZE = 6


async def _list(
    event: Message | CallbackQuery, services: Services, user: User, t: Translator, group: str, page: int
) -> None:
    try:
        order_group = OrderGroup(group)
    except ValueError:
        order_group = OrderGroup.ACTIVE
    page = max(0, page)
    orders = await services.orders.list_user_orders(user.user_id, order_group, page=page, page_size=PAGE_SIZE)
    text, markup = orders_list_view(t, orders, order_group.value, page, PAGE_SIZE)
    await show(event, text, markup)


@router.message(MenuButton("menu.orders"))
async def menu_orders(
    message: Message, state: FSMContext, services: Services, user: User, t: Translator
) -> None:
    await state.clear()
    await _list(message, services, user, t, "active", 0)


@router.callback_query(OrdersListCB.filter())
async def cb_orders(
    callback: CallbackQuery, callback_data: OrdersListCB, services: Services, user: User, t: Translator
) -> None:
    await _list(callback, services, user, t, callback_data.group, callback_data.page)


@router.callback_query(OrderCB.filter(F.action == "view"))
async def cb_order_view(
    callback: CallbackQuery,
    callback_data: OrderCB,
    state: FSMContext,
    services: Services,
    user: User,
    t: Translator,
) -> None:
    await state.clear()
    order = await services.orders.get_user_order(callback_data.order_id, user.user_id)
    text, markup = order_details_view(t, order, user)
    await show(callback, text, markup)


@router.callback_query(OrderCB.filter(F.action == "checkout"))
async def cb_order_checkout(
    callback: CallbackQuery,
    callback_data: OrderCB,
    state: FSMContext,
    services: Services,
    user: User,
    t: Translator,
) -> None:
    await state.clear()
    order = await services.orders.get_user_order(callback_data.order_id, user.user_id)
    if order.status not in OPEN_ORDER_STATUSES:
        text, markup = order_details_view(t, order, user)
        await show(callback, text, markup)
        return
    await render_checkout(callback, services, order, user, t)


@router.callback_query(OrderCB.filter(F.action == "cancel"))
async def cb_order_cancel(
    callback: CallbackQuery, callback_data: OrderCB, services: Services, user: User, t: Translator
) -> None:
    order = await services.orders.cancel_order(callback_data.order_id, user.user_id)
    text, markup = order_details_view(t, order, user)
    await show(callback, t("checkout.cancelled", order_id=order.public_id) + "\n\n" + text, markup)


# --- promo code ------------------------------------------------------------------
@router.callback_query(OrderCB.filter(F.action == "promo"))
async def cb_promo(callback: CallbackQuery, callback_data: OrderCB, state: FSMContext, t: Translator) -> None:
    await state.set_state(CheckoutStates.promo_code)
    await state.update_data(order_id=callback_data.order_id)
    back = OrderCB(action="checkout", order_id=callback_data.order_id).pack()
    await show(callback, t("checkout.ask_promo"), cancel_kb(t, back))


@router.message(CheckoutStates.promo_code, F.text, NotMenu())
async def promo_input(
    message: Message, state: FSMContext, services: Services, user: User, t: Translator
) -> None:
    data = await state.get_data()
    order_id = data.get("order_id")
    if not order_id:
        await state.clear()
        raise NotFoundError("order")
    order = await services.orders.apply_discount(order_id, user.user_id, (message.text or "")[:32])
    await state.clear()
    await message.answer(t("checkout.promo_applied", discount=stars(order.discount_amount)))
    await render_checkout(message, services, order, user, t)


@router.callback_query(OrderCB.filter(F.action == "unpromo"))
async def cb_unpromo(
    callback: CallbackQuery, callback_data: OrderCB, services: Services, user: User, t: Translator
) -> None:
    order = await services.orders.remove_discount(callback_data.order_id, user.user_id)
    await render_checkout(callback, services, order, user, t)


# --- recipient --------------------------------------------------------------------
@router.callback_query(OrderCB.filter(F.action == "recip"))
async def cb_recipient(
    callback: CallbackQuery, callback_data: OrderCB, state: FSMContext, t: Translator
) -> None:
    await state.set_state(CheckoutStates.recipient)
    await state.update_data(order_id=callback_data.order_id)
    back = OrderCB(action="checkout", order_id=callback_data.order_id).pack()
    await show(callback, t("checkout.ask_recipient"), cancel_kb(t, back))


@router.message(CheckoutStates.recipient, F.text, NotMenu())
async def recipient_input(
    message: Message, state: FSMContext, services: Services, user: User, t: Translator
) -> None:
    data = await state.get_data()
    order_id = data.get("order_id")
    if not order_id:
        await state.clear()
        raise NotFoundError("order")
    order = await services.orders.set_recipient(order_id, user.user_id, (message.text or "")[:64])
    await state.clear()
    await message.answer(t("checkout.recipient_set", username=order.recipient_username))
    await render_checkout(message, services, order, user, t)


@router.callback_query(OrderCB.filter(F.action == "recipme"))
async def cb_recipient_me(
    callback: CallbackQuery, callback_data: OrderCB, services: Services, user: User, t: Translator
) -> None:
    order = await services.orders.set_recipient(callback_data.order_id, user.user_id, None)
    await render_checkout(callback, services, order, user, t)
