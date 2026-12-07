"""Idempotent start-up data: reference categories and the admin mirror table."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import AdminUser, ProductCategory

REFERENCE_CATEGORIES = [
    {
        "slug": "premium",
        "name": "Telegram Premium",
        "emoji": "💎",
        "sort_order": 1,
        "description": "Unlock all Telegram Premium features.",
    },
    {
        "slug": "stars",
        "name": "Telegram Stars",
        "emoji": "⭐",
        "sort_order": 2,
        "description": "Stars for gifts, reactions, subscriptions and Mini Apps.",
    },
    {
        "slug": "gifts",
        "name": "Telegram Gifts",
        "emoji": "🎁",
        "sort_order": 3,
        "description": "Official Telegram gifts, delivered to your profile.",
    },
    {
        "slug": "other",
        "name": "Other Digital Products",
        "emoji": "🛍",
        "sort_order": 4,
        "description": "More digital products and services.",
    },
]


async def ensure_reference_data(session: AsyncSession) -> None:
    for row in REFERENCE_CATEGORIES:
        await session.execute(
            insert(ProductCategory).values(**row).on_conflict_do_nothing(index_elements=["slug"])
        )
    await session.commit()


async def sync_admins(session: AsyncSession, admin_ids: list[int]) -> None:
    """Mirror ADMIN_USER_IDS into admin_users (env stays the authority for access checks)."""
    existing = {a.user_id: a for a in (await session.execute(select(AdminUser))).scalars()}
    for admin_id in admin_ids:
        if admin_id in existing:
            existing[admin_id].is_active = True
        else:
            session.add(AdminUser(user_id=admin_id, role="admin", is_active=True))
    for user_id, admin in existing.items():
        if user_id not in admin_ids:
            admin.is_active = False
    await session.commit()
