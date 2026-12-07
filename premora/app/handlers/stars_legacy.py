"""Legacy Telegram Stars payments.

The shop no longer sells for Stars, but orders and top-ups paid with Stars before the switch to so'm
can still be refunded by Telegram. Telegram reports such refunds with a ``refunded_payment`` service
message; this router reconciles them (idempotently) and tells the administrators.
"""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message

from app.database.models import User
from app.services.container import Services
from app.utils.text import stars

router = Router(name="stars_legacy")


@router.message(F.refunded_payment)
async def on_refunded_payment(message: Message, services: Services, user: User) -> None:
    rp = message.refunded_payment
    assert rp is not None
    payment = await services.payments.reconcile_refunded_payment(user.user_id, rp.telegram_payment_charge_id)
    if payment is not None:
        await services.ctx.notifier.to_admins(
            f"↩️ Telegram reported a refund of {stars(rp.total_amount)} for payment "
            f"<code>{payment.public_id}</code> (user <code>{user.user_id}</code>)"
        )
