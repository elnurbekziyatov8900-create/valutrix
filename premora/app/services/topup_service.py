"""Wallet top-ups in so'm.

Money reaches the wallet only through :meth:`TopupService.credit`, which locks the payment row,
moves it PENDING → SUCCEEDED exactly once and writes the ledger entry. Every provider (admin review
of a card transfer or a Click QR payment, Payme, Click) ends in that one method.

Card transfers and Click QR payments reach us with no machine-readable reference, so the customer
uploads the receipt and an admin checks the bank or Click Business before crediting. To make that
check reliable, every open Click QR top-up has its own amount, and a receipt image is accepted once.
"""

from __future__ import annotations

import hashlib
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from aiogram.types import BufferedInputFile
from sqlalchemy import or_, select, text

from app.config import SHOP_CURRENCY
from app.database.models import (
    ActorType,
    Payment,
    PaymentMethod,
    PaymentPurpose,
    PaymentStatus,
    TransactionType,
    utcnow,
)
from app.database.repositories import UserRepository
from app.i18n import Translator
from app.logger import get_logger
from app.payments import CardTransferProvider, ClickQrProvider, TopupInstructions, TopupProvider
from app.payments.click import ClickProvider
from app.payments.payme import PaymeProvider
from app.services.audit_service import AuditService
from app.services.errors import NotFoundError, PremoraError, ValidationError
from app.services.wallet_service import WalletService
from app.utils.ids import new_payment_public_id
from app.utils.text import esc, money

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.services.container import AppContext
    from app.services.notification_service import NotificationService

log = get_logger(__name__)
REDIRECT_TTL = timedelta(hours=12)
# Paid outside the bot and confirmed by an admin from the receipt.
MANUAL_METHODS = frozenset({PaymentMethod.CARD_TRANSFER, PaymentMethod.CLICK_QR})
# A Click QR top-up costs up to this many so'm more than asked, so that open amounts never repeat.
UNIQUE_TAIL = 100
_UNIQUE_AMOUNT_LOCK = 0x50524D4F  # pg_advisory_xact_lock key for picking Click QR amounts


class TopupService:
    def __init__(self, session: AsyncSession, ctx: AppContext, values: dict[str, Any] | None = None) -> None:
        self.session = session
        self.ctx = ctx
        self._values = values
        self.users = UserRepository(session)
        self.wallet = WalletService(session)

    # --- configuration ---------------------------------------------------------------
    async def values(self) -> dict[str, Any]:
        if self._values is None:
            from app.services.settings_service import SettingsService

            self._values = await SettingsService(self.session, self.ctx.settings_cache).all()
        return self._values

    def providers(self) -> dict[PaymentMethod, TopupProvider]:
        settings = self.ctx.settings
        providers: list[TopupProvider] = [
            CardTransferProvider(),
            ClickQrProvider(),
            PaymeProvider(settings),
            ClickProvider(settings),
        ]
        return {p.method: p for p in providers}

    async def enabled_methods(self) -> list[PaymentMethod]:
        values = await self.values()
        return [m for m, p in self.providers().items() if p.enabled(values)]

    async def instructions(self, payment: Payment) -> TopupInstructions | None:
        provider = self.providers().get(payment.method)
        if provider is None or payment.status is not PaymentStatus.PENDING:
            return None
        return provider.instructions(payment, await self.values())

    # --- customer side -----------------------------------------------------------------
    async def create(
        self, user_id: int, amount: int, method: PaymentMethod
    ) -> tuple[Payment, TopupInstructions]:
        values = await self.values()
        low, high = int(values["topup_min"]), int(values["topup_max"])
        if not low <= amount <= high:
            raise ValidationError("amount", i18n_key="error.topup_amount", min=low, max=high)
        provider = self.providers().get(method)
        if provider is None or not provider.enabled(values):
            raise ValidationError("method", i18n_key="error.topup_method")
        user = await self.users.get_for_update(user_id)
        if user is None:
            raise NotFoundError("user")
        now = utcnow()
        requested = amount
        if method in MANUAL_METHODS:
            existing = await self._open_manual_topup(user_id, method)
            if existing is not None:
                await self.session.commit()
                return existing, provider.instructions(existing, values)
            expires_at = now + timedelta(minutes=int(values["card_transfer_ttl_min"]))
        else:
            expires_at = now + REDIRECT_TTL
        if method is PaymentMethod.CLICK_QR:
            amount = await self._unique_amount(amount)
        payment = Payment(
            public_id=new_payment_public_id(),
            user_id=user_id,
            purpose=PaymentPurpose.WALLET_TOPUP,
            method=method,
            status=PaymentStatus.PENDING,
            amount=amount,
            currency=SHOP_CURRENCY,
            provider=provider.provider,
            provider_data={"requested": requested} if amount != requested else {},
            expires_at=expires_at,
        )
        self.session.add(payment)
        await self.session.commit()
        log.info("topup.created", payment=payment.public_id, method=method.value, amount=amount)
        return payment, provider.instructions(payment, values)

    async def _unique_amount(self, amount: int) -> int:
        """The smallest amount from ``amount`` up that no open Click QR top-up has.

        Serialised with a transaction-level advisory lock so two customers never get the same amount;
        the lock is released by the commit that stores the new top-up.
        """
        await self.session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _UNIQUE_AMOUNT_LOCK})
        stmt = select(Payment.amount).where(
            Payment.purpose == PaymentPurpose.WALLET_TOPUP,
            Payment.method == PaymentMethod.CLICK_QR,
            Payment.status == PaymentStatus.PENDING,
            Payment.amount >= amount,
            Payment.amount < amount + UNIQUE_TAIL,
        )
        taken = set((await self.session.execute(stmt)).scalars())
        for candidate in range(amount, amount + UNIQUE_TAIL):
            if candidate not in taken:
                return candidate
        raise ValidationError("busy", i18n_key="error.topup_busy")

    async def _open_manual_topup(self, user_id: int, method: PaymentMethod) -> Payment | None:
        stmt = (
            select(Payment)
            .where(
                Payment.user_id == user_id,
                Payment.purpose == PaymentPurpose.WALLET_TOPUP,
                Payment.method == method,
                Payment.status == PaymentStatus.PENDING,
                or_(Payment.expires_at > utcnow(), Payment.receipt_file_id.is_not(None)),
            )
            .order_by(Payment.id.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_for_user(self, public_id: str, user_id: int, *, for_update: bool = False) -> Payment:
        stmt = select(Payment).where(
            Payment.public_id == public_id.strip().upper(),
            Payment.purpose == PaymentPurpose.WALLET_TOPUP,
        )
        if for_update:
            stmt = stmt.with_for_update().execution_options(populate_existing=True)
        payment = (await self.session.execute(stmt)).scalar_one_or_none()
        if payment is None or payment.user_id != user_id:
            raise NotFoundError("topup")
        return payment

    async def submit_receipt(self, public_id: str, user_id: int, image: bytes, filename: str) -> Payment:
        """Store the receipt photo (as a Telegram file) and ask the administrators to review it.

        The Telegram upload is slow, so it runs without holding the payment's row lock: the state is
        checked under the lock, the lock is released, the photo is sent, then the row is locked again
        and the file id stored only if the top-up is still waiting for a receipt.
        """
        payment = await self.get_for_user(public_id, user_id, for_update=True)
        self._ensure_receipt_allowed(payment)
        digest = hashlib.sha256(image).hexdigest()
        if await self._receipt_used(digest, payment.id):
            raise ValidationError("duplicate receipt", i18n_key="error.receipt_duplicate")
        user = await self.users.get(user_id)
        assert user is not None
        await self.session.commit()
        file_id = await self.ctx.notifier.topup_for_review(
            payment, user, BufferedInputFile(image, filename=filename or "receipt.jpg")
        )
        if file_id is None:
            raise PremoraError("receipt not delivered", i18n_key="error.receipt_failed")
        payment = await self.get_for_user(public_id, user_id, for_update=True)
        self._ensure_manual_pending(payment)
        payment.receipt_file_id = file_id
        payment.provider_data = {**payment.provider_data, "receipt_sha256": digest}
        await self.session.commit()
        log.info("topup.receipt", payment=payment.public_id)
        return payment

    async def _receipt_used(self, digest: str, payment_id: int) -> bool:
        """Whether this exact image was already sent for another top-up (one receipt, one credit)."""
        stmt = (
            select(Payment.id)
            .where(
                Payment.purpose == PaymentPurpose.WALLET_TOPUP,
                Payment.id != payment_id,
                Payment.provider_data["receipt_sha256"].astext == digest,
            )
            .limit(1)
        )
        return (await self.session.execute(stmt)).first() is not None

    def _ensure_receipt_allowed(self, payment: Payment) -> None:
        self._ensure_manual_pending(payment)
        if (
            payment.receipt_file_id is None
            and payment.expires_at is not None
            and payment.expires_at <= utcnow()
        ):
            raise ValidationError("expired", i18n_key="error.topup_state")

    async def cancel_by_user(self, public_id: str, user_id: int) -> Payment:
        payment = await self.get_for_user(public_id, user_id, for_update=True)
        if payment.status is not PaymentStatus.PENDING or payment.receipt_file_id is not None:
            raise ValidationError("state", i18n_key="error.topup_state")
        payment.status = PaymentStatus.CANCELLED
        payment.cancel_reason = "cancelled by user"
        await self.session.commit()
        return payment

    @staticmethod
    def _ensure_manual_pending(payment: Payment) -> None:
        if payment.method not in MANUAL_METHODS or payment.status is not PaymentStatus.PENDING:
            raise ValidationError("state", i18n_key="error.topup_state")

    # --- money in --------------------------------------------------------------------------
    async def _lock(self, payment_id: int) -> Payment | None:
        stmt = (
            select(Payment)
            .where(Payment.id == payment_id, Payment.purpose == PaymentPurpose.WALLET_TOPUP)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def credit(
        self,
        payment_id: int,
        amount: int,
        *,
        actor_id: int | None,
        provider_tx_id: str | None = None,
    ) -> bool:
        """Credit a PENDING top-up once. Returns False when it was already settled."""
        if amount <= 0:
            raise ValidationError("amount", i18n_key="error.bad_amount")
        payment = await self._lock(payment_id)
        if payment is None or payment.status is not PaymentStatus.PENDING:
            await self.session.commit()
            return False
        user = await self.users.get_for_update(payment.user_id)
        assert user is not None
        now = utcnow()
        payment.status = PaymentStatus.SUCCEEDED
        payment.amount = amount
        payment.paid_at = now
        payment.reviewed_by = actor_id
        payment.reviewed_at = now
        if provider_tx_id is not None:
            payment.provider_tx_id = provider_tx_id
        self.wallet.credit(
            user,
            amount,
            type=TransactionType.TOPUP,
            description=f"Top-up {payment.public_id} ({payment.method.value})",
            payment_id=payment.id,
            actor_type=ActorType.ADMIN if actor_id else ActorType.SYSTEM,
            actor_id=actor_id,
        )
        AuditService(self.session).record(
            "topup.credit",
            actor_id=actor_id,
            actor_type=ActorType.ADMIN if actor_id else ActorType.SYSTEM,
            entity_type="payment",
            entity_id=payment.public_id,
            details={"amount": amount, "method": payment.method.value},
        )
        await self.session.commit()
        log.info("topup.credited", payment=payment.public_id, amount=amount, actor=actor_id)
        # Payment webhooks must answer fast, so the Telegram message goes out after the reply.
        t = Translator(user.language_code)
        text = t("topup.credited", amount=money(amount), balance=money(user.balance))
        self.ctx.spawn(_notify_user(self.ctx.notifier, user.user_id, text))
        return True

    async def reject(self, payment_id: int, *, actor_id: int, reason: str) -> bool:
        payment = await self._lock(payment_id)
        if payment is None or payment.status is not PaymentStatus.PENDING:
            await self.session.commit()
            return False
        payment.status = PaymentStatus.CANCELLED
        payment.cancel_reason = reason[:255]
        payment.reviewed_by = actor_id
        payment.reviewed_at = utcnow()
        AuditService(self.session).record(
            "topup.reject",
            actor_id=actor_id,
            entity_type="payment",
            entity_id=payment.public_id,
            details={"reason": reason[:255]},
        )
        await self.session.commit()
        user = await self.users.get(payment.user_id)
        if user is not None:
            t = Translator(user.language_code)
            await self.ctx.notifier.to_user(
                user.user_id,
                t(
                    "topup.rejected",
                    topup_id=payment.public_id,
                    amount=money(payment.amount),
                    reason=esc(reason[:255]),
                ),
            )
        return True

    async def get(self, payment_id: int) -> Payment | None:
        return await self.session.get(Payment, payment_id)

    async def list_for_review(self, limit: int = 20) -> list[Payment]:
        stmt = (
            select(Payment)
            .where(
                Payment.purpose == PaymentPurpose.WALLET_TOPUP,
                Payment.status == PaymentStatus.PENDING,
                Payment.receipt_file_id.is_not(None),
            )
            .order_by(Payment.id)
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars())

    async def expire_stale(self) -> list[Payment]:
        """Cancel unpaid top-ups past their deadline. A top-up with a receipt waits for an admin."""
        stmt = (
            select(Payment)
            .where(
                Payment.purpose == PaymentPurpose.WALLET_TOPUP,
                Payment.status == PaymentStatus.PENDING,
                Payment.expires_at <= utcnow(),
                Payment.receipt_file_id.is_(None),
                Payment.method != PaymentMethod.TELEGRAM_STARS,
            )
            .with_for_update(skip_locked=True)
            .limit(200)
        )
        expired = list((await self.session.execute(stmt)).scalars())
        for payment in expired:
            # Payme/Click top-ups that a provider already bound are cancelled by the provider flow.
            if payment.provider_data.get("state") == 1:
                continue
            payment.status = PaymentStatus.CANCELLED
            payment.cancel_reason = "expired"
        await self.session.commit()
        return [p for p in expired if p.status is PaymentStatus.CANCELLED]


def topup_status(payment: Payment) -> str:
    if payment.status is PaymentStatus.SUCCEEDED:
        return "succeeded"
    if payment.status is PaymentStatus.PENDING:
        return "review" if payment.receipt_file_id else "pending"
    return "cancelled"


async def _notify_user(notifier: NotificationService, user_id: int, text: str) -> None:
    await notifier.to_user(user_id, text)
