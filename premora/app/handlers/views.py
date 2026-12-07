"""Pure presenters: build (text, keyboard) for each screen. No I/O here."""

from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup

from app.database.models import SupportMessage, SupportTicket
from app.i18n import Translator
from app.keyboards import user as kb
from app.utils.text import esc, fmt_dt, truncate


def ticket_view(
    t: Translator, ticket: SupportTicket, messages: list[SupportMessage], order_public_id: str | None
) -> tuple[str, InlineKeyboardMarkup]:
    parts = []
    for msg in messages:
        who = t("support.you") if msg.sender_type.value == "USER" else t("support.team")
        body = esc(truncate(msg.text or "", 400)) if msg.text else ""
        attachment = " 📎" if msg.file_id else ""
        parts.append(f"<b>{who}</b> · <i>{fmt_dt(msg.created_at)}</i>{attachment}\n{body}")
    text = t(
        "support.ticket_view",
        ticket_id=ticket.id,
        status=t(f"ticket.{ticket.status.value}"),
        order=order_public_id or "—",
        messages="\n\n".join(parts),
    )
    return truncate(text, 4000), kb.ticket_kb(t, ticket)
