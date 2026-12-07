"""Click SHOP API.

The customer pays on my.click.uz; Click then calls ``POST /payments/click/prepare`` (action 0) and
``POST /payments/click/complete`` (action 1) with form-encoded fields signed by
``md5(click_trans_id + service_id + SECRET + merchant_trans_id [+ merchant_prepare_id] + amount +
action + sign_time)``. We always answer HTTP 200 JSON with Click's error codes.

``merchant_trans_id`` is the top-up's public id, ``merchant_prepare_id`` its numeric id. Money reaches
the wallet only through :meth:`TopupService.credit`, which settles a top-up exactly once.
"""

from __future__ import annotations

import hashlib
import hmac
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, Any
from urllib.parse import urlencode

from aiohttp import web
from sqlalchemy import select

from app.config import Settings
from app.database.models import Payment, PaymentMethod, PaymentPurpose, PaymentStatus, utcnow
from app.logger import get_logger
from app.payments.base import TopupInstructions

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.services.container import AppContext

log = get_logger(__name__)

PROVIDER = "click"
PAY_URL = "https://my.click.uz/services/pay"

OK = 0
ERR_SIGN = -1
ERR_AMOUNT = -2
ERR_ACTION = -3
ERR_ALREADY_PAID = -4
ERR_NOT_FOUND = -5
ERR_TX_NOT_FOUND = -6
ERR_REQUEST = -8
ERR_CANCELLED = -9

NOTES = {
    OK: "Success",
    ERR_SIGN: "SIGN CHECK FAILED!",
    ERR_AMOUNT: "Incorrect parameter amount",
    ERR_ACTION: "Action not found",
    ERR_ALREADY_PAID: "Already paid",
    ERR_NOT_FOUND: "Top-up does not exist",
    ERR_TX_NOT_FOUND: "Transaction does not exist",
    ERR_REQUEST: "Error in request from click",
    ERR_CANCELLED: "Transaction cancelled",
}

REQUIRED = (
    "click_trans_id",
    "service_id",
    "merchant_trans_id",
    "amount",
    "action",
    "error",
    "sign_time",
    "sign_string",
)


class ClickProvider:
    method = PaymentMethod.CLICK
    provider = PROVIDER

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def enabled(self, values: dict[str, Any]) -> bool:
        s = self.settings
        return bool(s.click_service_id and s.click_merchant_id and s.click_secret_key)

    def pay_url(self, payment: Payment) -> str:
        query: dict[str, Any] = {
            "service_id": self.settings.click_service_id,
            "merchant_id": self.settings.click_merchant_id,
            "amount": payment.amount,
            "transaction_param": payment.public_id,
        }
        if self.settings.click_merchant_user_id:
            query["merchant_user_id"] = self.settings.click_merchant_user_id
        if self.settings.webapp_url:
            query["return_url"] = f"{self.settings.webapp_url}#/wallet"
        return f"{PAY_URL}?{urlencode(query)}"

    def instructions(self, payment: Payment, values: dict[str, Any]) -> TopupInstructions:
        return TopupInstructions("redirect", url=self.pay_url(payment), expires_at=payment.expires_at)


def signature(fields: dict[str, str], secret: str, *, complete: bool) -> str:
    raw = (
        fields["click_trans_id"]
        + fields["service_id"]
        + secret
        + fields["merchant_trans_id"]
        + (fields.get("merchant_prepare_id", "") if complete else "")
        + fields["amount"]
        + fields["action"]
        + fields["sign_time"]
    )
    return hashlib.md5(raw.encode()).hexdigest()  # noqa: S324 - Click's signature scheme


def _same_amount(raw: str, amount: int) -> bool:
    try:
        return Decimal(raw) == amount
    except InvalidOperation:
        return False


class ClickError(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(code)
        self.code = code


class ClickMerchant:
    def __init__(self, session: AsyncSession, ctx: AppContext) -> None:
        self.session = session
        self.ctx = ctx
        self.settings = ctx.settings

    def _verify(self, fields: dict[str, str], *, complete: bool) -> None:
        if any(not fields.get(k) for k in REQUIRED) or (complete and not fields.get("merchant_prepare_id")):
            raise ClickError(ERR_REQUEST)
        secret = self.settings.click_secret_key
        assert secret is not None
        expected = signature(fields, secret.get_secret_value(), complete=complete)
        if not hmac.compare_digest(expected, fields["sign_string"].lower()):
            raise ClickError(ERR_SIGN)
        if fields["service_id"] != str(self.settings.click_service_id):
            raise ClickError(ERR_REQUEST)
        if fields["action"] != ("1" if complete else "0"):
            raise ClickError(ERR_ACTION)

    async def _payment(self, fields: dict[str, str]) -> Payment:
        stmt = (
            select(Payment)
            .where(
                Payment.public_id == fields["merchant_trans_id"].strip().upper()[:32],
                Payment.purpose == PaymentPurpose.WALLET_TOPUP,
                Payment.method == PaymentMethod.CLICK,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        payment = (await self.session.execute(stmt)).scalar_one_or_none()
        if payment is None:
            raise ClickError(ERR_NOT_FOUND)
        return payment

    @staticmethod
    def _check_state(payment: Payment, amount: str) -> None:
        if payment.status is PaymentStatus.SUCCEEDED:
            raise ClickError(ERR_ALREADY_PAID)
        if payment.status is not PaymentStatus.PENDING:
            raise ClickError(ERR_CANCELLED)
        if not _same_amount(amount, payment.amount):
            raise ClickError(ERR_AMOUNT)

    async def prepare(self, fields: dict[str, str]) -> dict[str, Any]:
        self._verify(fields, complete=False)
        payment = await self._payment(fields)
        self._check_state(payment, fields["amount"])
        if payment.expires_at is not None and payment.expires_at <= utcnow():
            payment.status = PaymentStatus.CANCELLED
            payment.cancel_reason = "expired"
            await self.session.commit()
            raise ClickError(ERR_CANCELLED)
        payment.provider = PROVIDER
        payment.provider_tx_id = fields["click_trans_id"][:64]
        payment.provider_data = {
            "click_trans_id": fields["click_trans_id"][:64],
            "click_paydoc_id": fields.get("click_paydoc_id", "")[:64],
            "prepared_at": utcnow().isoformat(),
        }
        await self.session.commit()
        log.info("click.prepared", payment=payment.public_id, tx=payment.provider_tx_id)
        return {"merchant_prepare_id": payment.id}

    async def complete(self, fields: dict[str, str]) -> dict[str, Any]:
        from app.services.topup_service import TopupService

        self._verify(fields, complete=True)
        payment = await self._payment(fields)
        if (
            fields["merchant_prepare_id"] != str(payment.id)
            or payment.provider_tx_id != fields["click_trans_id"]
        ):
            raise ClickError(ERR_TX_NOT_FOUND)
        if payment.status is PaymentStatus.SUCCEEDED and _same_amount(fields["amount"], payment.amount):
            # Click repeats complete when it lost our answer: confirm the same transaction again.
            await self.session.commit()
            return {"merchant_confirm_id": payment.id}
        self._check_state(payment, fields["amount"])
        try:
            click_error = int(fields["error"])
        except ValueError:
            raise ClickError(ERR_REQUEST) from None
        if click_error < 0:
            payment.status = PaymentStatus.CANCELLED
            payment.cancel_reason = f"click: error {click_error}"
            await self.session.commit()
            log.info("click.cancelled", payment=payment.public_id, error=click_error)
            raise ClickError(ERR_CANCELLED)
        # The row is locked and PENDING, so credit() settles it in this same transaction.
        credited = await TopupService(self.session, self.ctx).credit(
            payment.id, payment.amount, actor_id=None, provider_tx_id=payment.provider_tx_id
        )
        assert credited
        log.info("click.completed", payment=payment.public_id, tx=payment.provider_tx_id)
        return {"merchant_confirm_id": payment.id}


async def _handle(request: web.Request, *, complete: bool) -> web.Response:
    from app.web.keys import CTX_KEY

    ctx = request.app[CTX_KEY]
    form = await request.post()
    fields = {k: v for k, v in form.items() if isinstance(v, str)}
    response: dict[str, Any] = {
        "click_trans_id": fields.get("click_trans_id"),
        "merchant_trans_id": fields.get("merchant_trans_id"),
    }
    code = OK
    try:
        async with ctx.session_factory() as session:
            merchant = ClickMerchant(session, ctx)
            try:
                result = await (merchant.complete(fields) if complete else merchant.prepare(fields))
                response.update(result)
            except ClickError as exc:
                await session.rollback()
                code = exc.code
    except Exception:
        log.exception("click.failed")
        code = ERR_REQUEST
    if code == ERR_SIGN:
        log.warning("click.bad_sign", remote=request.remote)
    response["error"] = code
    response["error_note"] = NOTES[code]
    return web.json_response(response)


async def click_prepare(request: web.Request) -> web.Response:
    return await _handle(request, complete=False)


async def click_complete(request: web.Request) -> web.Response:
    return await _handle(request, complete=True)
