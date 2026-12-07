"""Runtime-editable bot settings stored in ``bot_settings`` with a short in-process cache."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import BotSetting
from app.services.audit_service import AuditService

DEFAULTS: dict[str, Any] = {
    "maintenance_mode": False,
    "sales_enabled": True,
    "auto_fulfillment": False,
    "support_username": None,
    "topup_cards": [],  # [{"label": "Humo", "number": "9860…", "holder": "…"}]
    "topup_click_qr": None,  # https://indoor.click.uz/pay?id=… (the shop's Click QR)
    "topup_min": 5_000,
    "topup_max": 10_000_000,
    "card_transfer_ttl_min": 120,
    "welcome_banner": None,  # Telegram file_id of the /start photo
}
BOOL_KEYS = ("maintenance_mode", "sales_enabled", "auto_fulfillment")


@dataclass
class SettingsCache:
    ttl: float = 15.0
    _values: dict[str, Any] = field(default_factory=dict)
    _loaded_at: float = 0.0

    def fresh(self) -> bool:
        return bool(self._values) and time.monotonic() - self._loaded_at < self.ttl

    def store(self, values: dict[str, Any]) -> None:
        self._values = dict(values)
        self._loaded_at = time.monotonic()

    def invalidate(self) -> None:
        self._values = {}
        self._loaded_at = 0.0


class SettingsService:
    def __init__(
        self, session: AsyncSession, cache: SettingsCache, env_defaults: dict[str, Any] | None = None
    ):
        self.session = session
        self.cache = cache
        self.env_defaults = env_defaults or {}

    async def all(self) -> dict[str, Any]:
        if self.cache.fresh():
            return dict(self.cache._values)
        values = {**DEFAULTS, **{k: v for k, v in self.env_defaults.items() if v is not None}}
        rows = (await self.session.execute(select(BotSetting))).scalars()
        for row in rows:
            values[row.key] = row.value
        self.cache.store(values)
        return values

    async def get(self, key: str) -> Any:
        return (await self.all()).get(key, DEFAULTS.get(key))

    async def set(self, key: str, value: Any, *, actor_id: int | None) -> None:
        if key not in DEFAULTS:
            raise KeyError(key)
        row = await self.session.get(BotSetting, key)
        old = row.value if row else None
        if row is None:
            self.session.add(BotSetting(key=key, value=value, updated_by=actor_id))
        else:
            row.value = value
            row.updated_by = actor_id
        AuditService(self.session).record(
            "settings.update",
            actor_id=actor_id,
            entity_type="setting",
            entity_id=key,
            details={"old": old, "new": value},
        )
        await self.session.commit()
        self.cache.invalidate()

    async def toggle(self, key: str, *, actor_id: int | None) -> bool:
        if key not in BOOL_KEYS:
            raise KeyError(key)
        new_value = not bool(await self.get(key))
        await self.set(key, new_value, actor_id=actor_id)
        return new_value
