from __future__ import annotations

from sqlalchemy import select

from app.database.models import Payment, PaymentStatus, Transaction
from app.database.repositories.base import BaseRepository


class PaymentRepository(BaseRepository):
    async def get_by_payload(self, payload: str, *, for_update: bool = False) -> Payment | None:
        stmt = select(Payment).where(Payment.invoice_payload == payload)
        if for_update:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_by_charge_id(self, charge_id: str, *, for_update: bool = False) -> Payment | None:
        stmt = select(Payment).where(Payment.telegram_payment_charge_id == charge_id)
        if for_update:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_succeeded_for_order(self, order_id: int) -> Payment | None:
        stmt = (
            select(Payment)
            .where(Payment.order_id == order_id, Payment.status == PaymentStatus.SUCCEEDED)
            .order_by(Payment.id.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalars().first()

    async def list_pending_for_order(self, order_id: int) -> list[Payment]:
        stmt = select(Payment).where(Payment.order_id == order_id, Payment.status == PaymentStatus.PENDING)
        return list((await self.session.execute(stmt)).scalars())

    async def list_transactions(
        self, user_id: int | None = None, limit: int = 15, offset: int = 0
    ) -> list[Transaction]:
        stmt = select(Transaction).order_by(Transaction.id.desc()).limit(limit).offset(offset)
        if user_id is not None:
            stmt = stmt.where(Transaction.user_id == user_id)
        return list((await self.session.execute(stmt)).scalars())
