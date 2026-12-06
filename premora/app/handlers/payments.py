"""Telegram Stars payment flow + wallet.

Only a ``successful_payment`` service message (sent by Telegram after the charge) can mark an order
as paid. Callback buttons merely *request* an invoice.
"""

from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, PreCheckoutQuery

from app.database.models import User
from app.filters import MenuButton
from app.handlers.common import show
from app.handlers.views import wallet_history_text, wallet_view
from app.i18n import Translator
from app.keyboards.callbacks import OrderCB, WalletCB
from app.keyboards.user import back_kb, topup_kb
from app.logger import get_logger
from app.services.container import Services
from app.services.payment_service import OutcomeKind, SuccessfulPaymentData
from app.utils.text import esc, stars

log = get_logger(__name__)
router = Router(name="payments")


# --- order payment --------------------------------------------------------------
@router.callback_query(OrderCB.filter(F.action == "stars"))
async def cb_pay_stars(
    callback: CallbackQuery, callback_data: OrderCB, services: Services, user: User, t: Translator
) -> None:
    await services.payments.create_order_invoice(callback_data.order_id, user.user_id)
    await callback.answer()
    if isinstance(callback.message, Message):
        await callback.message.answer(t("checkout.invoice_sent"))


@router.callback_query(OrderCB.filter(F.action == "wallet"))
async def cb_pay_wallet(
    callback: CallbackQuery, callback_data: OrderCB, services: Services, user: User, t: Translator
) -> None:
    order = await services.payments.pay_with_wallet(callback_data.order_id, user.user_id)
    await show(callback, t("checkout.wallet_paid", order_id=order.public_id))
    auto = bool(await services.config.get("auto_fulfillment"))
    await services.checkout.after_order_paid(order, user, auto_enabled=auto)


# --- Telegram payment updates ----------------------------------------------------
@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery, services: Services, t: Translator) -> None:
    """Must be answered within 10 seconds: read-only validation, always answers."""
    try:
        error_key = await services.payments.validate_pre_checkout(
            user_id=query.from_user.id,
            payload=query.invoice_payload,
            currency=query.currency,
            total_amount=query.total_amount,
        )
    except Exception:
        log.exception("pre_checkout.failed", payload=query.invoice_payload)
        error_key = "error.generic"
    if error_key is None:
        await query.answer(ok=True)
    else:
        log.info("pre_checkout.rejected", payload=query.invoice_payload, reason=error_key)
        await query.answer(ok=False, error_message=t(error_key)[:250])


@router.message(F.successful_payment)
async def on_successful_payment(message: Message, services: Services, user: User, t: Translator) -> None:
    sp = message.successful_payment
    assert sp is not None
    outcome = await services.payments.process_successful_payment(
        user.user_id,
        SuccessfulPaymentData(
            currency=sp.currency,
            total_amount=sp.total_amount,
            invoice_payload=sp.invoice_payload,
            telegram_payment_charge_id=sp.telegram_payment_charge_id,
            provider_payment_charge_id=sp.provider_payment_charge_id,
        ),
    )
    notifier = services.ctx.notifier
    if outcome.kind is OutcomeKind.ORDER_PAID and outcome.order is not None:
        auto = bool(await services.config.get("auto_fulfillment"))
        await services.checkout.after_order_paid(outcome.order, user, auto_enabled=auto)
    elif outcome.kind is OutcomeKind.TOPUP_CREDITED:
        await message.answer(
            t("payment.topup_credited", amount=stars(outcome.amount), balance=stars(user.balance))
        )
        await notifier.to_admins(
            f"👛 Wallet top-up {stars(outcome.amount)} · {esc(user.display_name)} "
            f"(<code>{user.user_id}</code>)"
        )
    elif outcome.kind is OutcomeKind.AUTO_REFUNDED:
        await message.answer(t("payment.auto_refunded", amount=stars(outcome.amount)))
        await notifier.to_admins(
            f"↩️ Auto-refunded unmatched payment {stars(outcome.amount)} from <code>{user.user_id}</code> "
            f"({esc(outcome.reason or '')})"
        )
    elif outcome.kind is OutcomeKind.CREDITED_TO_WALLET:
        await message.answer(t("payment.credited_to_wallet", amount=stars(outcome.amount)))
        await notifier.to_admins(
            f"⚠️ Refund failed — credited {stars(outcome.amount)} to wallet of <code>{user.user_id}</code> "
            f"({esc(outcome.reason or '')})"
        )
    # DUPLICATE: already processed — stay silent.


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


# --- wallet ---------------------------------------------------------------------
@router.message(MenuButton("menu.wallet"), F.chat.type == "private")
async def menu_wallet(message: Message, state: FSMContext, user: User, t: Translator) -> None:
    await state.clear()
    text, markup = wallet_view(t, user)
    await message.answer(text, reply_markup=markup)


@router.callback_query(WalletCB.filter(F.action == "home"))
async def cb_wallet(callback: CallbackQuery, user: User, t: Translator) -> None:
    text, markup = wallet_view(t, user)
    await show(callback, text, markup)


@router.callback_query(WalletCB.filter(F.action == "topup"))
async def cb_topup(callback: CallbackQuery, services: Services, t: Translator) -> None:
    await show(callback, t("wallet.choose_topup"), topup_kb(t, services.ctx.settings.wallet_topup_options))


@router.callback_query(WalletCB.filter(F.action == "amount"))
async def cb_topup_amount(
    callback: CallbackQuery, callback_data: WalletCB, services: Services, user: User, t: Translator
) -> None:
    await services.payments.create_topup_invoice(user.user_id, callback_data.amount)
    await callback.answer()
    if isinstance(callback.message, Message):
        await callback.message.answer(t("checkout.invoice_sent"))


@router.callback_query(WalletCB.filter(F.action == "history"))
async def cb_history(callback: CallbackQuery, services: Services, user: User, t: Translator) -> None:
    transactions = await services.wallet.history(user.user_id, limit=10)
    await show(callback, wallet_history_text(t, transactions), back_kb(t, WalletCB(action="home").pack()))
