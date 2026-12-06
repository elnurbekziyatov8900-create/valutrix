from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import ActorType, AuditLog
from app.logger import get_logger

log = get_logger(__name__)


class AuditService:
    """Append-only audit trail. Added to the caller's transaction (committed together)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def record(
        self,
        action: str,
        *,
        actor_id: int | None,
        actor_type: ActorType = ActorType.ADMIN,
        entity_type: str | None = None,
        entity_id: object = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.session.add(
            AuditLog(
                actor_type=actor_type,
                actor_id=actor_id,
                action=action,
                entity_type=entity_type,
                entity_id=None if entity_id is None else str(entity_id),
                details=details or {},
            )
        )
        log.info("audit", action=action, actor_id=actor_id, entity_type=entity_type, entity_id=entity_id)
