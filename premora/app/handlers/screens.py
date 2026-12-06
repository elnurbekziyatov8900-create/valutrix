"""Async screen helpers that load data and render a view (shared by several routers)."""

from __future__ import annotations

from aiogram.types import CallbackQuery, Message

from app.database.models import DeliveryMethod, Order, User
from app.handlers.common import show
from app.handlers.views import checkout_view
from app.i18n import Translator
from app.services.container import Services


async def render_checkout(
    event: Message | CallbackQuery, services: Services, order: Order, user: User, t: Translator
) -> None:
    code = None
    if order.discount_code_id:
        code = (await services.discounts.get(order.discount_code_id)).code
    text, markup = checkout_view(
        t, order, user, expiry_minutes=services.ctx.settings.order_expiry_minutes, discount_code=code
    )
    if (
        order.item.delivery_method is DeliveryMethod.MANUAL
        and order.recipient_user_id == user.user_id
        and not user.username
    ):
        text += "\n\n" + t("checkout.need_username")
    await show(event, text, markup)
