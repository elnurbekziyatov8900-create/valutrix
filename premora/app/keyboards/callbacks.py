"""Typed, validated callback data (aiogram parses & validates via pydantic; max 64 bytes)."""

from __future__ import annotations

from aiogram.filters.callback_data import CallbackData


class NavCB(CallbackData, prefix="nav"):
    action: str  # home | support | lang


class SupportCB(CallbackData, prefix="sup"):
    # new | pay | order | general | list | view | reply | close
    action: str
    ticket_id: int = 0
    order_id: str = ""
    payment: bool = False


class LangCB(CallbackData, prefix="lng"):
    code: str


class AdminCB(CallbackData, prefix="adm"):
    section: str
    action: str = ""
    id: int = 0
    page: int = 0
    extra: str = ""
