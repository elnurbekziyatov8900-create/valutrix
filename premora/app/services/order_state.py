"""Order state machine — the single place that defines legal status transitions."""

from __future__ import annotations

from app.database.models.enums import OrderStatus as S
from app.services.errors import OrderStateError

ALLOWED_TRANSITIONS: dict[S, frozenset[S]] = {
    S.PENDING: frozenset({S.WAITING_FOR_PAYMENT, S.PAID, S.CANCELLED}),
    S.WAITING_FOR_PAYMENT: frozenset({S.PAID, S.CANCELLED, S.PENDING}),
    S.PAID: frozenset({S.PROCESSING, S.DELIVERED, S.FAILED, S.REFUNDED}),
    S.PROCESSING: frozenset({S.DELIVERED, S.FAILED, S.REFUNDED}),
    S.FAILED: frozenset({S.PROCESSING, S.DELIVERED, S.REFUNDED}),
    S.DELIVERED: frozenset({S.REFUNDED}),
    S.CANCELLED: frozenset(),
    S.REFUNDED: frozenset(),
}


def can_transition(current: S, target: S) -> bool:
    return target in ALLOWED_TRANSITIONS.get(current, frozenset())


def ensure_transition(current: S, target: S) -> None:
    if not can_transition(current, target):
        raise OrderStateError(f"Illegal order transition {current} -> {target}")
