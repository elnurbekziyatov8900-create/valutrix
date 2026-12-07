from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import DiscountCode, DiscountType, utcnow
from app.database.repositories import OrderRepository
from app.services.audit_service import AuditService
from app.services.errors import DiscountError, NotFoundError, ValidationError


def compute_discount(discount: DiscountCode, subtotal: int) -> int:
    """Discount never brings the total below 1 Star (Telegram invoices need a positive amount)."""
    if discount.discount_type is DiscountType.PERCENT:
        amount = subtotal * discount.value // 100
    else:
        amount = discount.value
    return max(0, min(amount, subtotal - 1))


class DiscountService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_code(self, code: str) -> DiscountCode | None:
        stmt = select(DiscountCode).where(DiscountCode.code == code.strip().upper())
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def validate(
        self, code: str, *, user_id: int, product_id: int | None, subtotal: int, now: datetime | None = None
    ) -> DiscountCode:
        now = now or utcnow()
        discount = await self.get_by_code(code)
        if discount is None or not discount.is_active:
            raise DiscountError("unknown code")
        if discount.valid_until is not None and discount.valid_until < now:
            raise DiscountError("expired", i18n_key="error.discount_expired")
        if discount.max_uses is not None and discount.used_count >= discount.max_uses:
            raise DiscountError("exhausted", i18n_key="error.discount_exhausted")
        if discount.product_id is not None and discount.product_id != product_id:
            raise DiscountError("product", i18n_key="error.discount_not_applicable")
        if subtotal < discount.min_order_amount:
            raise DiscountError("min", i18n_key="error.discount_min_amount", amount=discount.min_order_amount)
        used = await OrderRepository(self.session).count_user_discount_uses(user_id, discount.id)
        if used >= discount.per_user_limit:
            raise DiscountError("per user", i18n_key="error.discount_used")
        if compute_discount(discount, subtotal) <= 0:
            raise DiscountError("zero", i18n_key="error.discount_not_applicable")
        return discount

    async def increment_usage(self, discount_id: int) -> None:
        await self.session.execute(
            update(DiscountCode)
            .where(DiscountCode.id == discount_id)
            .values(used_count=DiscountCode.used_count + 1)
        )

    # --- admin ---------------------------------------------------------------
    async def list(self, limit: int = 30) -> list[DiscountCode]:
        stmt = select(DiscountCode).order_by(DiscountCode.id.desc()).limit(limit)
        return list((await self.session.execute(stmt)).scalars())

    async def get(self, discount_id: int) -> DiscountCode:
        discount = await self.session.get(DiscountCode, discount_id)
        if discount is None:
            raise NotFoundError("discount")
        return discount

    async def create(
        self,
        *,
        code: str,
        discount_type: DiscountType,
        value: int,
        max_uses: int | None,
        actor_id: int,
        per_user_limit: int = 1,
        valid_until: datetime | None = None,
    ) -> DiscountCode:
        code = code.strip().upper()
        if not code.isalnum() or not 3 <= len(code) <= 32:
            raise ValidationError("code", i18n_key="admin.error.discount_code")
        if value <= 0 or (discount_type is DiscountType.PERCENT and value > 90):
            raise ValidationError("value", i18n_key="admin.error.discount_value")
        if await self.get_by_code(code):
            raise ValidationError("exists", i18n_key="admin.error.code_exists")
        discount = DiscountCode(
            code=code,
            discount_type=discount_type,
            value=value,
            max_uses=max_uses,
            per_user_limit=per_user_limit,
            valid_until=valid_until,
        )
        self.session.add(discount)
        await self.session.flush()
        AuditService(self.session).record(
            "discount.create",
            actor_id=actor_id,
            entity_type="discount_code",
            entity_id=discount.id,
            details={"code": code, "type": discount_type.value, "value": value, "max_uses": max_uses},
        )
        await self.session.commit()
        return discount

    async def toggle(self, discount_id: int, *, actor_id: int) -> DiscountCode:
        discount = await self.get(discount_id)
        discount.is_active = not discount.is_active
        AuditService(self.session).record(
            "discount.toggle",
            actor_id=actor_id,
            entity_type="discount_code",
            entity_id=discount_id,
            details={"is_active": discount.is_active},
        )
        await self.session.commit()
        return discount
