from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery

from app.handlers.common import show
from app.keyboards.admin import btn, home_row, rows
from app.keyboards.callbacks import AdminCB
from app.services.container import Services
from app.utils.text import esc, stars

router = Router(name="admin.stats")


@router.callback_query(AdminCB.filter(F.section == "stats"))
async def cb_stats(callback: CallbackQuery, services: Services) -> None:
    s = await services.stats.dashboard()
    conv = (s.referred_buyers / s.referred_users * 100) if s.referred_users else 0.0
    best = (
        "\n".join(
            f"  {i}. {esc(name)} — {count} sold · {stars(revenue)}"
            for i, (name, count, revenue) in enumerate(s.best_sellers, 1)
        )
        or "  —"
    )
    text = (
        "📊 <b>Statistics</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"👥 Total users: <b>{s.total_users}</b>\n"
        f"🆕 New today: <b>{s.new_today}</b> · this week: <b>{s.new_week}</b>\n"
        f"🔥 Active today: <b>{s.active_today}</b>\n\n"
        f"📦 Total orders: <b>{s.total_orders}</b>\n"
        f"✅ Paid orders: <b>{s.paid_orders}</b>\n"
        f"💳 Successful payments: <b>{s.successful_payments}</b>\n"
        f"💰 Revenue: <b>{stars(s.revenue)}</b>\n"
        f"↩️ Refunded: <b>{stars(s.refunded)}</b>\n"
        f"⏳ Awaiting payment: <b>{s.pending_payment}</b>\n"
        f"🛎 Need fulfillment: <b>{s.needs_fulfillment}</b>\n"
        f"👛 Wallet balances (liability): <b>{stars(s.wallet_liability)}</b>\n\n"
        f"🔗 Referred users: <b>{s.referred_users}</b> · buyers: <b>{s.referred_buyers}</b> ({conv:.1f}%)\n\n"
        f"🏆 <b>Best sellers</b>\n{best}"
    )
    await show(callback, text, rows([btn("🔗 By source", "refs"), btn("🔄 Refresh", "stats")], home_row()))
