from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Order, OrderItem, OrderStatus, Payment, PaymentStatus, User, utcnow
from app.database.models.enums import REVENUE_ORDER_STATUSES


@dataclass(slots=True)
class DashboardStats:
    total_users: int
    new_today: int
    new_week: int
    active_today: int
    total_orders: int
    paid_orders: int
    successful_payments: int
    revenue: int
    refunded: int
    pending_payment: int
    needs_fulfillment: int
    referred_users: int
    referred_buyers: int
    wallet_liability: int
    best_sellers: list[tuple[str, int, int]]


class StatsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _scalar(self, stmt) -> int:  # type: ignore[no-untyped-def]
        return int((await self.session.execute(stmt)).scalar_one() or 0)

    async def dashboard(self) -> DashboardStats:
        now = utcnow()
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = day_start - timedelta(days=day_start.weekday())
        revenue_statuses = list(REVENUE_ORDER_STATUSES)

        best = (
            await self.session.execute(
                select(
                    OrderItem.product_name,
                    func.count(OrderItem.id),
                    func.coalesce(func.sum(Order.total_amount), 0),
                )
                .join(Order, Order.id == OrderItem.order_id)
                .where(Order.status.in_(revenue_statuses))
                .group_by(OrderItem.product_name)
                .order_by(func.count(OrderItem.id).desc())
                .limit(5)
            )
        ).all()

        return DashboardStats(
            total_users=await self._scalar(select(func.count(User.user_id))),
            new_today=await self._scalar(
                select(func.count(User.user_id)).where(User.first_seen_at >= day_start)
            ),
            new_week=await self._scalar(
                select(func.count(User.user_id)).where(User.first_seen_at >= week_start)
            ),
            active_today=await self._scalar(
                select(func.count(User.user_id)).where(User.last_seen_at >= day_start)
            ),
            total_orders=await self._scalar(select(func.count(Order.id))),
            paid_orders=await self._scalar(
                select(func.count(Order.id)).where(Order.status.in_(revenue_statuses))
            ),
            successful_payments=await self._scalar(
                select(func.count(Payment.id)).where(
                    Payment.status.in_([PaymentStatus.SUCCEEDED, PaymentStatus.REFUNDED])
                )
            ),
            revenue=await self._scalar(
                select(func.coalesce(func.sum(Order.total_amount), 0)).where(
                    Order.status.in_(revenue_statuses)
                )
            ),
            refunded=await self._scalar(
                select(func.coalesce(func.sum(Order.total_amount), 0)).where(
                    Order.status == OrderStatus.REFUNDED
                )
            ),
            pending_payment=await self._scalar(
                select(func.count(Order.id)).where(
                    Order.status.in_([OrderStatus.PENDING, OrderStatus.WAITING_FOR_PAYMENT]),
                    Order.expires_at > now,
                )
            ),
            needs_fulfillment=await self._scalar(
                select(func.count(Order.id)).where(
                    Order.status.in_([OrderStatus.PAID, OrderStatus.PROCESSING, OrderStatus.FAILED])
                )
            ),
            referred_users=await self._scalar(
                select(func.count(User.user_id)).where(User.referral_source_id.is_not(None))
            ),
            referred_buyers=await self._scalar(
                select(func.count(func.distinct(Order.user_id))).where(
                    Order.referral_source_id.is_not(None), Order.status.in_(revenue_statuses)
                )
            ),
            wallet_liability=await self._scalar(select(func.coalesce(func.sum(User.balance), 0))),
            best_sellers=[(r[0], int(r[1]), int(r[2])) for r in best],
        )
