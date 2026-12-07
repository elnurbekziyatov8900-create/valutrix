"""Click QR: the shop's Click payment QR (``indoor.click.uz``).

The customer opens the link (or scans the QR) in the Click app and pays the exact amount of the top-up.
Click sends us no callback for these payments, so the customer uploads the Click receipt and an
administrator finds the payment in Click Business before confirming it: the wallet is credited only
then, through :meth:`TopupService.credit`. Each open Click QR top-up has its own amount (see
``TopupService``), which is how the admin tells payments apart.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import parse_qs, urlsplit

from app.database.models import Payment, PaymentMethod
from app.payments.base import TopupInstructions

HOST = "indoor.click.uz"
_ID = re.compile(r"\d{1,20}")


def click_qr_url(text: str | None) -> str | None:
    """The canonical ``https://indoor.click.uz/pay?id=…&t=…`` link, or None when ``text`` is not one.

    Accepts the link read from the QR (with or without ``https://``) or just the numeric QR id.
    """
    raw = (text or "").strip()
    if _ID.fullmatch(raw):
        return f"https://{HOST}/pay?id={raw}&t=0"
    if "://" not in raw:
        raw = f"https://{raw}"
    parts = urlsplit(raw)
    if parts.scheme not in {"http", "https"} or parts.hostname != HOST or parts.path.rstrip("/") != "/pay":
        return None
    query = parse_qs(parts.query)
    qr_id = (query.get("id") or [""])[0]
    kind = (query.get("t") or ["0"])[0]
    if not _ID.fullmatch(qr_id) or not kind.isdigit():
        return None
    return f"https://{HOST}/pay?id={qr_id}&t={kind}"


class ClickQrProvider:
    method = PaymentMethod.CLICK_QR
    provider = "click_qr"

    def enabled(self, values: dict[str, Any]) -> bool:
        return click_qr_url(values.get("topup_click_qr")) is not None

    def instructions(self, payment: Payment, values: dict[str, Any]) -> TopupInstructions:
        return TopupInstructions(
            "click_qr", url=click_qr_url(values.get("topup_click_qr")), expires_at=payment.expires_at
        )
