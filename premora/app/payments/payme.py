"""Payme (Paycom) Merchant API.

The customer pays on Payme's checkout page; Payme then calls ``POST /payments/payme`` with JSON-RPC
(CheckPerformTransaction → CreateTransaction → PerformTransaction, plus Cancel/Check/GetStatement).
Payme always expects HTTP 200: errors travel in the JSON-RPC body. Amounts are in tiyin (so'm × 100),
times in milliseconds. A Payme transaction is bound to exactly one top-up (``payments.provider_tx_id``)
and its lifecycle lives in ``payments.provider_data`` (create/perform/cancel time, state, reason).

Money reaches the wallet only through :meth:`TopupService.credit`.
"""

from __future__ import annotations

import base64
import binascii
import hmac
import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from aiohttp import web
from sqlalchemy import BigInteger, cast, select

from app.config import Settings
from app.database.models import (
    ActorType,
    Payment,
    PaymentMethod,
    PaymentPurpose,
    PaymentStatus,
    TransactionType,
)
from app.database.repositories import UserRepository
from app.logger import get_logger
from app.payments.base import TopupInstructions
from app.services.audit_service import AuditService
from app.services.wallet_service import WalletService

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.services.container import AppContext

log = get_logger(__name__)

PROVIDER = "payme"
TIMEOUT_MS = 12 * 3_600_000  # Payme cancels transactions that stay unperformed for 12 hours
REASON_TIMEOUT = 4

STATE_CREATED = 1
STATE_PERFORMED = 2
STATE_CANCELLED = -1
STATE_REFUNDED = -2

ERR_AMOUNT = -31001
ERR_NOT_FOUND = -31003
ERR_CANNOT_CANCEL = -31007
ERR_CANNOT_PERFORM = -31008
ERR_ACCOUNT = -31050
ERR_AUTH = -32504
ERR_PARSE = -32700
ERR_REQUEST = -32600
ERR_METHOD = -32601
ERR_SYSTEM = -32400

MESSAGES: dict[int, dict[str, str]] = {
    ERR_AMOUNT: {"ru": "Неверная сумма", "uz": "Noto'g'ri summa", "en": "Invalid amount"},
    ERR_NOT_FOUND: {
        "ru": "Транзакция не найдена",
        "uz": "Tranzaksiya topilmadi",
        "en": "Transaction not found",
    },
    ERR_CANNOT_CANCEL: {
        "ru": "Невозможно отменить: средства уже использованы",
        "uz": "Bekor qilib bo'lmaydi: mablag' ishlatilgan",
        "en": "Cannot cancel: the funds were already spent",
    },
    ERR_CANNOT_PERFORM: {
        "ru": "Невозможно выполнить операцию",
        "uz": "Amalni bajarib bo'lmaydi",
        "en": "Unable to perform the operation",
    },
    ERR_ACCOUNT: {
        "ru": "Пополнение не найдено или уже оплачивается",
        "uz": "To'ldirish topilmadi yoki allaqachon to'lanmoqda",
        "en": "Top-up not found or already being paid",
    },
    ERR_AUTH: {"ru": "Недостаточно привилегий", "uz": "Ruxsat yo'q", "en": "Insufficient privileges"},
    ERR_PARSE: {"ru": "Ошибка разбора JSON", "uz": "JSON xatosi", "en": "Parse error"},
    ERR_REQUEST: {"ru": "Неверный запрос", "uz": "Noto'g'ri so'rov", "en": "Invalid request"},
    ERR_METHOD: {"ru": "Метод не найден", "uz": "Metod topilmadi", "en": "Method not found"},
    ERR_SYSTEM: {"ru": "Системная ошибка", "uz": "Tizim xatosi", "en": "System error"},
}


def now_ms() -> int:
    return int(time.time() * 1000)


def _ms(dt: datetime | None) -> int | None:
    return int(dt.timestamp() * 1000) if dt is not None else None


class RpcError(Exception):
    def __init__(self, code: int, data: str | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.data = data


def rpc_error(request_id: Any, code: int, data: str | None = None) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": MESSAGES[code]}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": request_id, "error": error}


# --- checkout redirect -----------------------------------------------------------------------
class PaymeProvider:
    method = PaymentMethod.PAYME
    provider = PROVIDER

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def enabled(self, values: dict[str, Any]) -> bool:
        return bool(self.settings.payme_merchant_id and self.settings.payme_key)

    def checkout_url(self, payment: Payment) -> str:
        parts = [
            f"m={self.settings.payme_merchant_id}",
            f"ac.topup_id={payment.public_id}",
            f"a={payment.amount * 100}",
        ]
        if self.settings.webapp_url:
            parts.append(f"c={self.settings.webapp_url}#/wallet")
        host = "checkout.test.paycom.uz" if self.settings.payme_test_mode else "checkout.paycom.uz"
        return f"https://{host}/" + base64.b64encode(";".join(parts).encode()).decode()

    def instructions(self, payment: Payment, values: dict[str, Any]) -> TopupInstructions:
        return TopupInstructions("redirect", url=self.checkout_url(payment), expires_at=payment.expires_at)


# --- merchant API ------------------------------------------------------------------------------
def authorized(header: str | None, key: str) -> bool:
    if not header or not header.startswith("Basic "):
        return False
    try:
        decoded = base64.b64decode(header[6:].strip(), validate=True).decode()
    except (binascii.Error, UnicodeDecodeError):
        return False
    login, _, password = decoded.partition(":")
    return hmac.compare_digest(login.encode(), b"Paycom") & hmac.compare_digest(
        password.encode(), key.encode()
    )


class PaymeMerchant:
    """Handles one JSON-RPC call inside one DB session."""

    def __init__(self, session: AsyncSession, ctx: AppContext, *, clock: Callable[[], int] = now_ms) -> None:
        self.session = session
        self.ctx = ctx
        self.clock = clock

    async def handle(self, body: Any) -> dict[str, Any]:
        if not isinstance(body, dict):
            return rpc_error(None, ERR_REQUEST)
        request_id = body.get("id")
        method = body.get("method")
        params = body.get("params")
        if not isinstance(method, str) or not isinstance(params, dict):
            return rpc_error(request_id, ERR_REQUEST if isinstance(method, str) else ERR_METHOD)
        handler = {
            "CheckPerformTransaction": self.check_perform,
            "CreateTransaction": self.create,
            "PerformTransaction": self.perform,
            "CancelTransaction": self.cancel,
            "CheckTransaction": self.check,
            "GetStatement": self.statement,
        }.get(method)
        if handler is None:
            return rpc_error(request_id, ERR_METHOD)
        try:
            result = await handler(params)
        except RpcError as exc:
            await self.session.rollback()
            return rpc_error(request_id, exc.code, exc.data)
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    # --- lookups -----------------------------------------------------------------------------
    async def _topup_for(self, params: dict[str, Any]) -> Payment:
        """The PENDING Payme top-up named by ``account.topup_id`` with the exact amount, locked."""
        account = params.get("account")
        topup_id = account.get("topup_id") if isinstance(account, dict) else None
        if not isinstance(topup_id, str) or not topup_id:
            raise RpcError(ERR_ACCOUNT, "topup_id")
        stmt = (
            select(Payment)
            .where(
                Payment.public_id == topup_id.strip().upper(),
                Payment.purpose == PaymentPurpose.WALLET_TOPUP,
                Payment.method == PaymentMethod.PAYME,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        payment = (await self.session.execute(stmt)).scalar_one_or_none()
        if payment is None:
            raise RpcError(ERR_ACCOUNT, "topup_id")
        amount = params.get("amount")
        if isinstance(amount, bool) or not isinstance(amount, int) or amount != payment.amount * 100:
            raise RpcError(ERR_AMOUNT, "amount")
        expires = _ms(payment.expires_at)
        if payment.status is not PaymentStatus.PENDING or (expires is not None and expires <= self.clock()):
            raise RpcError(ERR_ACCOUNT, "topup_id")
        return payment

    async def _by_tx(self, params: dict[str, Any]) -> Payment:
        tx_id = params.get("id")
        if not isinstance(tx_id, str) or not tx_id:
            raise RpcError(ERR_NOT_FOUND)
        payment = await self._find_tx(tx_id)
        if payment is None:
            raise RpcError(ERR_NOT_FOUND)
        return payment

    async def _find_tx(self, tx_id: str) -> Payment | None:
        stmt = (
            select(Payment)
            .where(Payment.provider == PROVIDER, Payment.provider_tx_id == tx_id[:64])
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    @staticmethod
    def _state(payment: Payment) -> int:
        return int(payment.provider_data.get("state", 0))

    @staticmethod
    def _summary(payment: Payment) -> dict[str, Any]:
        data = payment.provider_data
        return {
            "create_time": int(data.get("create_time", 0)),
            "perform_time": int(data.get("perform_time", 0)),
            "cancel_time": int(data.get("cancel_time", 0)),
            "transaction": str(payment.id),
            "state": int(data.get("state", 0)),
            "reason": data.get("reason"),
        }

    def _set(self, payment: Payment, **changes: Any) -> None:
        payment.provider_data = {**payment.provider_data, **changes}  # new dict → JSONB change tracked

    def _timeout_cancel(self, payment: Payment) -> None:
        self._set(payment, state=STATE_CANCELLED, cancel_time=self.clock(), reason=REASON_TIMEOUT)
        payment.status = PaymentStatus.CANCELLED
        payment.cancel_reason = "payme: timeout"

    # --- methods -----------------------------------------------------------------------------
    async def check_perform(self, params: dict[str, Any]) -> dict[str, Any]:
        payment = await self._topup_for(params)
        if payment.provider_tx_id is not None and self._state(payment) == STATE_CREATED:
            raise RpcError(ERR_ACCOUNT, "topup_id")
        await self.session.commit()
        return {"allow": True}

    async def create(self, params: dict[str, Any]) -> dict[str, Any]:
        tx_id = params.get("id")
        sent_at = params.get("time")
        if not isinstance(tx_id, str) or not tx_id or len(tx_id) > 64:
            raise RpcError(ERR_REQUEST, "id")
        if isinstance(sent_at, bool) or not isinstance(sent_at, int):
            raise RpcError(ERR_REQUEST, "time")
        existing = await self._find_tx(tx_id)
        if existing is not None:
            if self._state(existing) != STATE_CREATED:
                raise RpcError(ERR_CANNOT_PERFORM)
            if self.clock() - int(existing.provider_data["create_time"]) > TIMEOUT_MS:
                self._timeout_cancel(existing)
                await self.session.commit()
                raise RpcError(ERR_CANNOT_PERFORM)
            await self.session.commit()
            summary = self._summary(existing)
            return {k: summary[k] for k in ("create_time", "transaction", "state")}

        payment = await self._topup_for(params)
        if payment.provider_tx_id is not None and payment.provider_tx_id != tx_id:
            raise RpcError(ERR_ACCOUNT, "topup_id")  # another Payme transaction is paying this top-up
        now = self.clock()
        if now - sent_at > TIMEOUT_MS:
            raise RpcError(ERR_CANNOT_PERFORM)
        payment.provider = PROVIDER
        payment.provider_tx_id = tx_id
        payment.provider_data = {"create_time": now, "time": sent_at, "state": STATE_CREATED}
        await self.session.commit()
        log.info("payme.created", payment=payment.public_id, tx=tx_id)
        return {"create_time": now, "transaction": str(payment.id), "state": STATE_CREATED}

    async def perform(self, params: dict[str, Any]) -> dict[str, Any]:
        from app.services.topup_service import TopupService

        payment = await self._by_tx(params)
        state = self._state(payment)
        if state == STATE_PERFORMED:
            await self.session.commit()
            return {
                "transaction": str(payment.id),
                "perform_time": int(payment.provider_data["perform_time"]),
                "state": STATE_PERFORMED,
            }
        if state != STATE_CREATED or payment.status is not PaymentStatus.PENDING:
            raise RpcError(ERR_CANNOT_PERFORM)
        now = self.clock()
        if now - int(payment.provider_data["create_time"]) > TIMEOUT_MS:
            self._timeout_cancel(payment)
            await self.session.commit()
            raise RpcError(ERR_CANNOT_PERFORM)
        self._set(payment, state=STATE_PERFORMED, perform_time=now)
        await self.session.flush()
        # The row is locked and PENDING, so credit() settles it in this same transaction.
        credited = await TopupService(self.session, self.ctx).credit(
            payment.id, payment.amount, actor_id=None, provider_tx_id=payment.provider_tx_id
        )
        assert credited
        log.info("payme.performed", payment=payment.public_id, tx=payment.provider_tx_id)
        return {"transaction": str(payment.id), "perform_time": now, "state": STATE_PERFORMED}

    async def cancel(self, params: dict[str, Any]) -> dict[str, Any]:
        payment = await self._by_tx(params)
        reason = params.get("reason")
        reason = reason if isinstance(reason, int) and not isinstance(reason, bool) else None
        state = self._state(payment)
        now = self.clock()
        if state == STATE_CREATED:
            self._set(payment, state=STATE_CANCELLED, cancel_time=now, reason=reason)
            payment.status = PaymentStatus.CANCELLED
            payment.cancel_reason = f"payme: reason {reason}"
        elif state == STATE_PERFORMED:
            user = await UserRepository(self.session).get_for_update(payment.user_id)
            assert user is not None
            if user.balance < payment.amount:
                raise RpcError(ERR_CANNOT_CANCEL)
            WalletService(self.session).debit(
                user,
                payment.amount,
                type=TransactionType.REFUND,
                description=f"Payme refund {payment.public_id}",
                payment_id=payment.id,
                actor_type=ActorType.SYSTEM,
            )
            self._set(payment, state=STATE_REFUNDED, cancel_time=now, reason=reason)
            payment.status = PaymentStatus.REFUNDED
            payment.refunded_at = datetime.fromtimestamp(now / 1000, UTC)
            payment.cancel_reason = f"payme: reason {reason}"
            AuditService(self.session).record(
                "topup.refund",
                actor_id=None,
                actor_type=ActorType.SYSTEM,
                entity_type="payment",
                entity_id=payment.public_id,
                details={"amount": payment.amount, "provider": PROVIDER, "reason": reason},
            )
        await self.session.commit()
        summary = self._summary(payment)
        return {k: summary[k] for k in ("transaction", "cancel_time", "state")}

    async def check(self, params: dict[str, Any]) -> dict[str, Any]:
        payment = await self._by_tx(params)
        await self.session.commit()
        return self._summary(payment)

    async def statement(self, params: dict[str, Any]) -> dict[str, Any]:
        start, end = params.get("from"), params.get("to")
        if not isinstance(start, int) or not isinstance(end, int):
            raise RpcError(ERR_REQUEST, "from")
        created = cast(Payment.provider_data["create_time"].astext, BigInteger)  # ms timestamps exceed int32
        stmt = (
            select(Payment)
            .where(
                Payment.provider == PROVIDER,
                Payment.provider_tx_id.is_not(None),
                created >= start,
                created <= end,
            )
            .order_by(created)
        )
        rows = (await self.session.execute(stmt)).scalars()
        transactions = [
            {
                "id": p.provider_tx_id,
                "time": int(p.provider_data.get("time", 0)),
                "amount": p.amount * 100,
                "account": {"topup_id": p.public_id},
                **self._summary(p),
                "receivers": None,
            }
            for p in rows
        ]
        return {"transactions": transactions}


async def payme_webhook(request: web.Request) -> web.Response:
    """``POST /payments/payme`` — always HTTP 200 with a JSON-RPC body."""
    from app.web.keys import CTX_KEY

    ctx = request.app[CTX_KEY]
    key = ctx.settings.payme_key
    raw = await request.read()
    try:
        body = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return web.json_response(rpc_error(None, ERR_PARSE))
    request_id = body.get("id") if isinstance(body, dict) else None
    if key is None or not authorized(request.headers.get("Authorization"), key.get_secret_value()):
        log.warning("payme.unauthorized", remote=request.remote)
        return web.json_response(rpc_error(request_id, ERR_AUTH))
    try:
        async with ctx.session_factory() as session:
            response = await PaymeMerchant(session, ctx).handle(body)
    except Exception:
        log.exception("payme.failed")
        response = rpc_error(request_id, ERR_SYSTEM)
    return web.json_response(response)
