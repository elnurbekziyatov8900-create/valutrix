from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.database.models import SupportMessage, SupportTicket, TicketStatus
from app.database.repositories.base import BaseRepository


class SupportRepository(BaseRepository):
    async def get(self, ticket_id: int, *, with_messages: bool = False) -> SupportTicket | None:
        stmt = select(SupportTicket).where(SupportTicket.id == ticket_id)
        if with_messages:
            stmt = stmt.options(selectinload(SupportTicket.messages))
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_for_user(self, user_id: int, limit: int = 10) -> list[SupportTicket]:
        stmt = (
            select(SupportTicket)
            .where(SupportTicket.user_id == user_id)
            .order_by(SupportTicket.id.desc())
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars())

    async def list_by_status(
        self, statuses: Iterable[TicketStatus], limit: int = 10, offset: int = 0
    ) -> list[SupportTicket]:
        stmt = (
            select(SupportTicket)
            .where(SupportTicket.status.in_(list(statuses)))
            .order_by(SupportTicket.last_message_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list((await self.session.execute(stmt)).scalars())

    async def recent_messages(self, ticket_id: int, limit: int = 8) -> list[SupportMessage]:
        stmt = (
            select(SupportMessage)
            .where(SupportMessage.ticket_id == ticket_id)
            .order_by(SupportMessage.id.desc())
            .limit(limit)
        )
        return list(reversed(list((await self.session.execute(stmt)).scalars())))
