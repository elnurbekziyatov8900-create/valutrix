from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import (
    ActorType,
    SenderType,
    SupportMessage,
    SupportTicket,
    TicketStatus,
    utcnow,
)
from app.database.repositories import OrderRepository, SupportRepository
from app.services.audit_service import AuditService
from app.services.errors import NotFoundError, ValidationError

MAX_OPEN_TICKETS = 3
MAX_TEXT = 3000
OPEN_STATUSES = (TicketStatus.OPEN, TicketStatus.IN_PROGRESS)


class SupportService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = SupportRepository(session)

    async def open_ticket(
        self,
        *,
        user_id: int,
        order_public_id: str | None,
        text: str | None,
        file_id: str | None = None,
        file_type: str | None = None,
        is_payment_issue: bool = False,
    ) -> SupportTicket:
        if not text and not file_id:
            raise ValidationError("empty", i18n_key="support.unsupported")
        open_count = (
            await self.session.execute(
                select(func.count(SupportTicket.id)).where(
                    SupportTicket.user_id == user_id, SupportTicket.status.in_(OPEN_STATUSES)
                )
            )
        ).scalar_one()
        if open_count >= MAX_OPEN_TICKETS:
            # Too many open requests: append to the latest one instead of spamming new tickets.
            latest = (await self.repo.list_for_user(user_id, limit=1))[0]
            await self.add_user_message(latest.id, user_id, text, file_id, file_type)
            return latest

        order_id: int | None = None
        if order_public_id:
            order = await OrderRepository(self.session).get_by_public_id(order_public_id)
            if order is None or order.user_id != user_id:
                raise NotFoundError("order")
            order_id = order.id
        subject = (
            (text or "Attachment").strip().splitlines()[0][:120] if (text or "").strip() else "Attachment"
        )
        ticket = SupportTicket(
            user_id=user_id,
            order_id=order_id,
            subject=subject,
            is_payment_issue=is_payment_issue,
            status=TicketStatus.OPEN,
            last_message_at=utcnow(),
        )
        self.session.add(ticket)
        await self.session.flush()
        self.session.add(
            SupportMessage(
                ticket_id=ticket.id,
                sender_type=SenderType.USER,
                sender_id=user_id,
                text=(text or "")[:MAX_TEXT] or None,
                file_id=file_id,
                file_type=file_type,
            )
        )
        await self.session.commit()
        return ticket

    async def get_user_ticket(self, ticket_id: int, user_id: int) -> SupportTicket:
        ticket = await self.repo.get(ticket_id)
        if ticket is None or ticket.user_id != user_id:
            raise NotFoundError("ticket")
        return ticket

    async def get(self, ticket_id: int) -> SupportTicket:
        ticket = await self.repo.get(ticket_id)
        if ticket is None:
            raise NotFoundError("ticket")
        return ticket

    async def add_user_message(
        self,
        ticket_id: int,
        user_id: int,
        text: str | None,
        file_id: str | None = None,
        file_type: str | None = None,
    ) -> SupportTicket:
        ticket = await self.get_user_ticket(ticket_id, user_id)
        if not text and not file_id:
            raise ValidationError("empty", i18n_key="support.unsupported")
        if ticket.status in (TicketStatus.RESOLVED, TicketStatus.CLOSED):
            ticket.status = TicketStatus.OPEN
            ticket.closed_at = None
        ticket.last_message_at = utcnow()
        self.session.add(
            SupportMessage(
                ticket_id=ticket.id,
                sender_type=SenderType.USER,
                sender_id=user_id,
                text=(text or "")[:MAX_TEXT] or None,
                file_id=file_id,
                file_type=file_type,
            )
        )
        await self.session.commit()
        return ticket

    async def add_admin_reply(self, ticket_id: int, admin_id: int, text: str) -> SupportTicket:
        ticket = await self.get(ticket_id)
        text = text.strip()
        if not text:
            raise ValidationError("empty")
        if ticket.status is TicketStatus.OPEN:
            ticket.status = TicketStatus.IN_PROGRESS
        ticket.last_message_at = utcnow()
        self.session.add(
            SupportMessage(
                ticket_id=ticket.id, sender_type=SenderType.ADMIN, sender_id=admin_id, text=text[:MAX_TEXT]
            )
        )
        AuditService(self.session).record(
            "ticket.reply", actor_id=admin_id, entity_type="support_ticket", entity_id=ticket.id
        )
        await self.session.commit()
        return ticket

    async def set_status(
        self,
        ticket_id: int,
        status: TicketStatus,
        *,
        actor_id: int,
        actor_type: ActorType = ActorType.ADMIN,
        user_id: int | None = None,
    ) -> SupportTicket:
        ticket = await (
            self.get_user_ticket(ticket_id, user_id) if user_id is not None else self.get(ticket_id)
        )
        ticket.status = status
        ticket.closed_at = utcnow() if status is TicketStatus.CLOSED else None
        AuditService(self.session).record(
            "ticket.status",
            actor_id=actor_id,
            actor_type=actor_type,
            entity_type="support_ticket",
            entity_id=ticket.id,
            details={"status": status.value},
        )
        await self.session.commit()
        return ticket

    async def list_user_tickets(self, user_id: int) -> list[SupportTicket]:
        return await self.repo.list_for_user(user_id)

    async def list_for_admin(self, statuses: tuple[TicketStatus, ...], page: int = 0) -> list[SupportTicket]:
        return await self.repo.list_by_status(statuses, limit=9, offset=page * 8)

    async def recent_messages(self, ticket_id: int, limit: int = 8) -> list[SupportMessage]:
        return await self.repo.recent_messages(ticket_id, limit)
