"""Internal Stars wallet. All balance changes go through here and are written to the ledger.

Callers must hold a row lock on the user (``UserRepository.get_for_update``) and commit.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import ActorType, Transaction, TransactionType, User
from app.database.repositories import PaymentRepository
from app.services.errors import InsufficientBalanceError, ValidationError


class WalletService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def credit(
        self,
        user: User,
        amount: int,
        *,
        type: TransactionType,
        description: str,
        payment_id: int | None = None,
        order_id: int | None = None,
        actor_type: ActorType = ActorType.SYSTEM,
        actor_id: int | None = None,
    ) -> Transaction:
        if amount <= 0:
            raise ValidationError("amount must be positive")
        user.balance += amount
        return self._write(
            user, amount, amount, type, description, payment_id, order_id, actor_type, actor_id
        )

    def debit(
        self,
        user: User,
        amount: int,
        *,
        type: TransactionType,
        description: str,
        payment_id: int | None = None,
        order_id: int | None = None,
        actor_type: ActorType = ActorType.USER,
        actor_id: int | None = None,
    ) -> Transaction:
        if amount <= 0:
            raise ValidationError("amount must be positive")
        if user.balance < amount:
            raise InsufficientBalanceError("balance", balance=user.balance, amount=amount)
        user.balance -= amount
        return self._write(
            user, amount, -amount, type, description, payment_id, order_id, actor_type, actor_id
        )

    def record_external(
        self,
        user: User,
        amount: int,
        *,
        type: TransactionType,
        description: str,
        payment_id: int | None = None,
        order_id: int | None = None,
        actor_type: ActorType = ActorType.SYSTEM,
        actor_id: int | None = None,
    ) -> Transaction:
        """Ledger entry for money that moved outside the wallet (direct Stars payment/refund)."""
        return self._write(
            user,
            amount,
            0,
            type,
            description,
            payment_id,
            order_id,
            actor_type,
            actor_id,
            include_balance=False,
        )

    def _write(
        self,
        user: User,
        amount: int,
        delta: int,
        type: TransactionType,
        description: str,
        payment_id: int | None,
        order_id: int | None,
        actor_type: ActorType,
        actor_id: int | None,
        *,
        include_balance: bool = True,
    ) -> Transaction:
        tx = Transaction(
            user_id=user.user_id,
            type=type,
            amount=amount,
            wallet_delta=delta,
            balance_after=user.balance if include_balance else None,
            order_id=order_id,
            payment_id=payment_id,
            actor_type=actor_type,
            actor_id=actor_id,
            description=description[:255],
        )
        self.session.add(tx)
        return tx

    async def adjust(self, user_id: int, delta: int, *, reason: str, actor_id: int) -> User:
        """Admin correction of a wallet balance (signed so'm amount, reason required)."""
        from app.database.repositories import UserRepository
        from app.services.audit_service import AuditService
        from app.services.errors import NotFoundError

        reason = reason.strip()
        if delta == 0 or not reason:
            raise ValidationError("adjustment")
        user = await UserRepository(self.session).get_for_update(user_id)
        if user is None:
            raise NotFoundError("user")
        kwargs = {
            "type": TransactionType.ADJUSTMENT,
            "description": f"Admin adjustment: {reason}",
            "actor_type": ActorType.ADMIN,
            "actor_id": actor_id,
        }
        if delta > 0:
            self.credit(user, delta, **kwargs)  # type: ignore[arg-type]
        else:
            self.debit(user, -delta, **kwargs)  # type: ignore[arg-type]
        AuditService(self.session).record(
            "wallet.adjust",
            actor_id=actor_id,
            entity_type="user",
            entity_id=str(user_id),
            details={"delta": delta, "reason": reason[:200]},
        )
        await self.session.commit()
        return user

    async def history(self, user_id: int, limit: int = 10) -> list[Transaction]:
        return await PaymentRepository(self.session).list_transactions(user_id, limit=limit)
