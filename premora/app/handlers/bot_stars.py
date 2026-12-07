"""Telegram Stars payments that fund the bot's own balance (the only Stars invoices the bot still sends).

The shop sells for so'm, so every other pre-checkout query is declined.
"""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message, PreCheckoutQuery

from app.services.bot_stars_service import BotStarsService, accept_fund_payment, is_fund_payload
from app.services.container import Services
from app.utils.text import stars

router = Router(name="bot_stars")


@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery, services: Services) -> None:
    ok = accept_fund_payment(
        services.ctx, query.from_user.id, query.currency, query.total_amount, query.invoice_payload
    )
    if ok:
        await query.answer(ok=True)
    else:
        await query.answer(ok=False, error_message="This invoice is no longer valid.")


@router.message(F.successful_payment)
async def on_fund_paid(message: Message, services: Services) -> None:
    paid = message.successful_payment
    assert paid is not None and message.from_user is not None
    if not is_fund_payload(paid.invoice_payload):
        return
    bot_stars = BotStarsService(services.session, services.ctx)
    await bot_stars.record_funding(message.from_user.id, paid.total_amount, paid.telegram_payment_charge_id)
    delivered = await bot_stars.retry_waiting()
    balance = await bot_stars.balance()
    lines = [f"✅ <b>+{stars(paid.total_amount)}</b> added to the bot's balance."]
    if balance is not None:
        lines.append(f"⭐ Balance now: <b>{stars(balance)}</b>")
    if delivered:
        lines.append(f"📦 Delivered {delivered} waiting order(s).")
    await services.ctx.notifier.to_admins("\n".join(lines))
