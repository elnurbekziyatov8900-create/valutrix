"""Card-to-card transfer: the customer pays one of the shop's cards and uploads the receipt;
an administrator checks the bank app and confirms the amount that actually arrived."""

from __future__ import annotations

from typing import Any

from app.database.models import Payment, PaymentMethod
from app.payments.base import TopupInstructions


def configured_cards(values: dict[str, Any]) -> list[dict[str, str]]:
    cards = values.get("topup_cards") or []
    return [
        {
            "label": str(c.get("label", "")),
            "number": str(c.get("number", "")),
            "holder": str(c.get("holder", "")),
        }
        for c in cards
        if isinstance(c, dict) and c.get("number")
    ]


class CardTransferProvider:
    method = PaymentMethod.CARD_TRANSFER
    provider = "card"

    def enabled(self, values: dict[str, Any]) -> bool:
        return bool(configured_cards(values))

    def instructions(self, payment: Payment, values: dict[str, Any]) -> TopupInstructions:
        return TopupInstructions("card", cards=configured_cards(values), expires_at=payment.expires_at)
