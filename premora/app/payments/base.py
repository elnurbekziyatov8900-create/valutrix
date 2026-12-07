from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

from app.database.models import Payment, PaymentMethod


@dataclass(slots=True)
class TopupInstructions:
    """What the Mini App shows after a top-up is created."""

    kind: Literal["card", "redirect", "click_qr"]
    cards: list[dict[str, str]] = field(default_factory=list)
    url: str | None = None
    expires_at: datetime | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "cards": self.cards,
            "url": self.url,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
        }


METHOD_LABELS = {
    PaymentMethod.CARD_TRANSFER: "Card transfer",
    PaymentMethod.CLICK_QR: "Click QR",
    PaymentMethod.PAYME: "Payme",
    PaymentMethod.CLICK: "Click",
}


def method_label(method: PaymentMethod) -> str:
    """How admin messages name a top-up method."""
    return METHOD_LABELS.get(method, method.value)


class TopupProvider(Protocol):
    method: PaymentMethod
    provider: str  # short code stored in payments.provider

    def enabled(self, values: dict[str, Any]) -> bool: ...

    def instructions(self, payment: Payment, values: dict[str, Any]) -> TopupInstructions: ...
