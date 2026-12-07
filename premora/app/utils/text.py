"""Formatting helpers shared by handlers and services."""

from __future__ import annotations

import html
import re
from datetime import datetime

DIVIDER = "━━━━━━━━━━━━━━━━━━"

_USERNAME_RE = re.compile(r"^@?([A-Za-z][A-Za-z0-9_]{3,31})$")
_CODE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,23}$")


def esc(value: object) -> str:
    """Escape user-controlled text for Telegram HTML."""
    return html.escape(str(value), quote=False)


def stars(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " ⭐"


def money(amount: int) -> str:
    """Shop amounts are whole so'm: ``10 250 so'm``."""
    return f"{amount:,}".replace(",", " ") + " so'm"


def mask_card(number: str) -> str:
    """``9860123412341234`` → ``•• 1234``"""
    return f"•• {number[-4:]}" if len(number) >= 4 else number


def fmt_dt(value: datetime | None) -> str:
    if value is None:
        return "—"
    return value.strftime("%Y-%m-%d %H:%M UTC")


def normalize_username(value: str) -> str | None:
    match = _USERNAME_RE.match(value.strip())
    return match.group(1) if match else None


def is_valid_code(value: str) -> bool:
    """Referral source / campaign codes: lowercase letters, digits, hyphen (no underscore)."""
    return bool(_CODE_RE.match(value))


def truncate(value: str, limit: int) -> str:
    return value if len(value) <= limit else value[: limit - 1] + "…"
