from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy import select

from app.database.models import Payment, PaymentPurpose, PaymentStatus
from app.handlers.common import show
from app.keyboards.admin import btn, cb, confirm_kb, home_row, rows
from app.keyboards.callbacks import AdminCB
from app.services.container import Services
from app.utils.text import fmt_dt, money

router = Router(name="admin.transactions")
PAGE = 15


@router.callback_query(AdminCB.filter((F.section == "tx") & (F.action == "")))
async def cb_transactions(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    page = max(0, callback_data.page)
    txs = await services.payments.payments.list_transactions(None, limit=PAGE + 1, offset=page * PAGE)
    lines = [f"💳 <b>Transactions</b> · page {page + 1}", ""]
    for tx in txs[:PAGE]:
        delta = f" ({'+' if tx.wallet_delta > 0 else ''}{tx.wallet_delta} wallet)" if tx.wallet_delta else ""
        lines.append(
            f"<code>#{tx.id}</code> {tx.type.value} · <b>{money(tx.amount)}</b>{delta}\n"
            f"   👤 <code>{tx.user_id}</code> · {fmt_dt(tx.created_at)}\n   <i>{tx.description}</i>"
        )
    if not txs:
        lines.append("No transactions yet.")
    pager = []
    if page:
        pager.append(btn("◀️", "tx", page=page - 1))
    if len(txs) > PAGE:
        pager.append(btn("▶️", "tx", page=page + 1))
    await show(
        callback, "\n".join(lines), rows(pager, [btn("👛 Wallet top-ups", "tx", "topups")], home_row())
    )


@router.callback_query(AdminCB.filter((F.section == "tx") & (F.action == "topups")))
async def cb_topups(callback: CallbackQuery, services: Services) -> None:
    stmt = (
        select(Payment)
        .where(Payment.purpose == PaymentPurpose.WALLET_TOPUP, Payment.status == PaymentStatus.SUCCEEDED)
        .order_by(Payment.id.desc())
        .limit(10)
    )
    payments = list((await services.session.execute(stmt)).scalars())
    buttons = [
        [btn(f"↩️ {p.public_id} · {money(p.amount)} · {p.user_id}", "tx", "refundtopup", extra=p.public_id)]
        for p in payments
    ]
    text = (
        "👛 <b>Recent wallet top-ups</b>\nTap one to refund it to the customer's Telegram Stars balance "
        "(only possible while the Stars are still in their wallet)."
    )
    await show(callback, text, rows(*buttons, home_row(cb("tx"))))


@router.callback_query(AdminCB.filter((F.section == "tx") & (F.action == "refundtopup")))
async def cb_refund_topup(callback: CallbackQuery, callback_data: AdminCB) -> None:
    await show(
        callback,
        f"↩️ Refund top-up <code>{callback_data.extra}</code> to Telegram Stars?",
        confirm_kb(cb("tx", "refundtopup_yes", extra=callback_data.extra), cb("tx", "topups")),
    )


@router.callback_query(AdminCB.filter((F.section == "tx") & (F.action == "refundtopup_yes")))
async def cb_refund_topup_yes(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    payment = await services.payments.refund_topup(callback_data.extra, actor_id=callback.from_user.id)
    await show(
        callback,
        f"✅ Top-up <code>{payment.public_id}</code> refunded ({money(payment.amount)}).",
        rows(home_row(cb("tx", "topups"))),
    )
