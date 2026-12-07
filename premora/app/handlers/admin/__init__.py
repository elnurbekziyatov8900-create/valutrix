"""Administrator panel. Every router here is guarded by AdminFilter (ADMIN_USER_IDS)."""

from __future__ import annotations

from aiogram import F, Router

from app.filters import AdminFilter
from app.handlers.admin import (
    ads,
    dashboard,
    discounts,
    orders,
    payments,
    products,
    referrals,
    settings,
    stats,
    tickets,
    topups,
    transactions,
    users,
)


def build_admin_router() -> Router:
    router = Router(name="admin")
    router.message.filter(AdminFilter(), F.chat.type == "private")
    router.callback_query.filter(AdminFilter())
    for module in (
        dashboard,
        stats,
        users,
        products,
        orders,
        topups,
        transactions,
        ads,
        referrals,
        discounts,
        settings,
        payments,
        tickets,
    ):
        router.include_router(module.router)
    return router
