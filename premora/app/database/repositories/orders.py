from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import func, select

from app.database.models import Order, OrderItem, OrderStatus
from app.database.repositories.base import BaseRepository


class OrderRepository(BaseRepository):
    async def get(self, order_id: int, *, for_update: bool = False) -> Order | None:
        stmt = select(Order).where(Order.id == order_id)
        if for_update:
            stmt = stmt.with_for_update(of=Order).execution_options(populate_existing=True)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_by_public_id(self, public_id: str, *, for_update: bool = False) -> Order | None:
        stmt = select(Order).where(Order.public_id == public_id.strip().upper())
        if for_update:
            stmt = stmt.with_for_update(of=Order).execution_options(populate_existing=True)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_by_idempotency_key(self, key: str) -> Order | None:
        stmt = select(Order).where(Order.idempotency_key == key)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def find_open_for_variant(self, user_id: int, variant_id: int, now: datetime) -> Order | None:
        stmt = (
            select(Order)
            .join(OrderItem, OrderItem.order_id == Order.id)
            .where(
                Order.user_id == user_id,
                OrderItem.variant_id == variant_id,
                Order.status.in_([OrderStatus.PENDING, OrderStatus.WAITING_FOR_PAYMENT]),
                Order.expires_at > now,
            )
            .order_by(Order.id.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalars().first()

    async def count_open(self, user_id: int, now: datetime) -> int:
        stmt = select(func.count(Order.id)).where(
            Order.user_id == user_id,
            Order.status.in_([OrderStatus.PENDING, OrderStatus.WAITING_FOR_PAYMENT]),
            Order.expires_at > now,
        )
        return int((await self.session.execute(stmt)).scalar_one())

    async def list_for_user(
        self, user_id: int, statuses: Iterable[OrderStatus] | None = None, limit: int = 10, offset: int = 0
    ) -> list[Order]:
        stmt = select(Order).where(Order.user_id == user_id)
        if statuses is not None:
            stmt = stmt.where(Order.status.in_(list(statuses)))
        stmt = stmt.order_by(Order.id.desc()).limit(limit).offset(offset)
        return list((await self.session.execute(stmt)).scalars())

    async def list_by_status(
        self, statuses: Iterable[OrderStatus] | None, limit: int = 10, offset: int = 0
    ) -> list[Order]:
        stmt = select(Order)
        if statuses is not None:
            stmt = stmt.where(Order.status.in_(list(statuses)))
        stmt = stmt.order_by(Order.id.desc()).limit(limit).offset(offset)
        return list((await self.session.execute(stmt)).scalars())

    async def list_expired(self, now: datetime, limit: int = 200) -> list[Order]:
        stmt = (
            select(Order)
            .where(
                Order.status.in_([OrderStatus.PENDING, OrderStatus.WAITING_FOR_PAYMENT]),
                Order.expires_at <= now,
            )
            .order_by(Order.id)
            .limit(limit)
            .with_for_update(skip_locked=True, of=Order)
            .execution_options(populate_existing=True)
        )
        return list((await self.session.execute(stmt)).scalars())

    async def count_user_discount_uses(self, user_id: int, discount_code_id: int) -> int:
        stmt = select(func.count(Order.id)).where(
            Order.user_id == user_id,
            Order.discount_code_id == discount_code_id,
            Order.status.notin_(
                [OrderStatus.CANCELLED, OrderStatus.PENDING, OrderStatus.WAITING_FOR_PAYMENT]
            ),
        )
        return int((await self.session.execute(stmt)).scalar_one())
