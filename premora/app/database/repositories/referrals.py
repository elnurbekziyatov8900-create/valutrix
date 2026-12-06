from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.database.models import (
    Order,
    ReferralCampaign,
    ReferralEvent,
    ReferralEventType,
    ReferralSource,
    User,
)
from app.database.models.enums import REVENUE_ORDER_STATUSES
from app.database.repositories.base import BaseRepository


@dataclass(slots=True, frozen=True)
class SourceStats:
    source_id: int | None
    code: str
    name: str
    users: int
    buyers: int
    purchases: int
    revenue: int
    revisits: int

    @property
    def conversion_rate(self) -> float:
        return (self.buyers / self.users * 100) if self.users else 0.0


class ReferralRepository(BaseRepository):
    async def get_source(self, source_id: int) -> ReferralSource | None:
        stmt = (
            select(ReferralSource)
            .options(selectinload(ReferralSource.campaigns))
            .where(ReferralSource.id == source_id)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_source_by_code(self, code: str) -> ReferralSource | None:
        stmt = select(ReferralSource).where(ReferralSource.code == code)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_source_by_key_hash(self, key_hash: str) -> ReferralSource | None:
        stmt = select(ReferralSource).where(
            ReferralSource.api_key_hash == key_hash, ReferralSource.is_active.is_(True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_sources(self) -> list[ReferralSource]:
        stmt = (
            select(ReferralSource).options(selectinload(ReferralSource.campaigns)).order_by(ReferralSource.id)
        )
        return list((await self.session.execute(stmt)).scalars())

    async def get_campaign(self, source_id: int, code: str) -> ReferralCampaign | None:
        stmt = select(ReferralCampaign).where(
            ReferralCampaign.source_id == source_id, ReferralCampaign.code == code
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_campaign_by_id(self, campaign_id: int) -> ReferralCampaign | None:
        return await self.session.get(ReferralCampaign, campaign_id)

    async def source_stats(self) -> list[SourceStats]:
        """Per-source funnel. Users are counted by first-touch attribution on ``users``,
        purchases/revenue by the attribution snapshot stored on each order."""
        users_q = (
            select(User.referral_source_id.label("sid"), func.count(User.user_id).label("users"))
            .group_by(User.referral_source_id)
            .subquery()
        )
        orders_q = (
            select(
                Order.referral_source_id.label("sid"),
                func.count(Order.id).label("purchases"),
                func.count(func.distinct(Order.user_id)).label("buyers"),
                func.coalesce(func.sum(Order.total_amount), 0).label("revenue"),
            )
            .where(Order.status.in_(list(REVENUE_ORDER_STATUSES)))
            .group_by(Order.referral_source_id)
            .subquery()
        )
        revisits_q = (
            select(ReferralEvent.source_id.label("sid"), func.count(ReferralEvent.id).label("revisits"))
            .where(ReferralEvent.event_type == ReferralEventType.REVISIT)
            .group_by(ReferralEvent.source_id)
            .subquery()
        )
        stmt = (
            select(
                ReferralSource.id,
                ReferralSource.code,
                ReferralSource.name,
                func.coalesce(users_q.c.users, 0),
                func.coalesce(orders_q.c.buyers, 0),
                func.coalesce(orders_q.c.purchases, 0),
                func.coalesce(orders_q.c.revenue, 0),
                func.coalesce(revisits_q.c.revisits, 0),
            )
            .outerjoin(users_q, users_q.c.sid == ReferralSource.id)
            .outerjoin(orders_q, orders_q.c.sid == ReferralSource.id)
            .outerjoin(revisits_q, revisits_q.c.sid == ReferralSource.id)
            .order_by(ReferralSource.id)
        )
        rows = (await self.session.execute(stmt)).all()
        result = [
            SourceStats(r[0], r[1], r[2], int(r[3]), int(r[4]), int(r[5]), int(r[6]), int(r[7])) for r in rows
        ]

        # Organic (no source) bucket.
        organic_users = (
            await self.session.execute(
                select(func.count(User.user_id)).where(User.referral_source_id.is_(None))
            )
        ).scalar_one()
        organic_orders = (
            await self.session.execute(
                select(
                    func.count(Order.id),
                    func.count(func.distinct(Order.user_id)),
                    func.coalesce(func.sum(Order.total_amount), 0),
                ).where(
                    Order.referral_source_id.is_(None),
                    Order.status.in_(list(REVENUE_ORDER_STATUSES)),
                )
            )
        ).one()
        result.append(
            SourceStats(
                None,
                "organic",
                "Organic",
                int(organic_users),
                int(organic_orders[1]),
                int(organic_orders[0]),
                int(organic_orders[2]),
                0,
            )
        )
        return result
