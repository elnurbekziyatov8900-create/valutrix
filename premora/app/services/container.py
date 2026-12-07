"""Application context (process-wide) and per-update service container."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from aiogram import Bot
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.fulfillment import FulfillmentRegistry
from app.i18n import Translator
from app.services.advertisement_service import AdvertisementService
from app.services.audit_service import AuditService
from app.services.checkout_service import CheckoutService
from app.services.discount_service import DiscountService
from app.services.fulfillment_service import FulfillmentService
from app.services.notification_service import NotificationService
from app.services.order_service import OrderService
from app.services.payment_service import PaymentGateway, PaymentService
from app.services.product_service import ProductService
from app.services.purchase_service import PurchaseService
from app.services.referral_service import ReferralService
from app.services.settings_service import SettingsCache, SettingsService
from app.services.stats_service import StatsService
from app.services.support_service import SupportService
from app.services.topup_service import TopupService
from app.services.user_service import UserService
from app.services.wallet_service import WalletService


@dataclass(slots=True)
class RequestState:
    """Mutable per-update holder visible to the error handler (outer middleware scope)."""

    translator: Translator | None = None


@dataclass(slots=True)
class AppContext:
    settings: Settings
    bot: Bot
    session_factory: async_sessionmaker[AsyncSession]
    gateway: PaymentGateway
    registry: FulfillmentRegistry
    notifier: NotificationService
    settings_cache: SettingsCache
    redis: Redis | None = None
    # Strong references to fire-and-forget jobs (e.g. delivery after a Mini App purchase).
    background_tasks: set[asyncio.Task[None]] = field(default_factory=set)

    def spawn(self, coro: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
        task = asyncio.create_task(coro)
        self.background_tasks.add(task)
        task.add_done_callback(self.background_tasks.discard)
        return task


class Services:
    """Lazily builds services bound to one DB session (one per Telegram update / HTTP request)."""

    def __init__(self, session: AsyncSession, ctx: AppContext) -> None:
        self.session = session
        self.ctx = ctx

    @cached_property
    def users(self) -> UserService:
        return UserService(self.session, self.ctx.settings.default_language)

    @cached_property
    def referrals(self) -> ReferralService:
        return ReferralService(self.session, self.ctx.settings.bot_username)

    @cached_property
    def products(self) -> ProductService:
        return ProductService(self.session)

    @cached_property
    def orders(self) -> OrderService:
        s = self.ctx.settings
        return OrderService(
            self.session, expiry_minutes=s.order_expiry_minutes, max_open_orders=s.max_open_orders_per_user
        )

    @cached_property
    def payments(self) -> PaymentService:
        s = self.ctx.settings
        return PaymentService(
            self.session,
            self.ctx.gateway,
            bot_username=s.bot_username,
            topup_options=s.wallet_topup_options,
            max_topup=s.wallet_max_topup,
        )

    @cached_property
    def purchase(self) -> PurchaseService:
        return PurchaseService(self.session, orders=self.orders, payments=self.payments)

    @cached_property
    def topups(self) -> TopupService:
        return TopupService(self.session, self.ctx)

    @cached_property
    def wallet(self) -> WalletService:
        return WalletService(self.session)

    @cached_property
    def discounts(self) -> DiscountService:
        return DiscountService(self.session)

    @cached_property
    def support(self) -> SupportService:
        return SupportService(self.session)

    @cached_property
    def ads(self) -> AdvertisementService:
        return AdvertisementService(self.session, self.ctx.settings.bot_username)

    @cached_property
    def stats(self) -> StatsService:
        return StatsService(self.session)

    @cached_property
    def audit(self) -> AuditService:
        return AuditService(self.session)

    @cached_property
    def config(self) -> SettingsService:
        return SettingsService(
            self.session,
            self.ctx.settings_cache,
            env_defaults={"support_username": self.ctx.settings.support_username},
        )

    @cached_property
    def fulfillment(self) -> FulfillmentService:
        return FulfillmentService(self.session, self.ctx.registry)

    @cached_property
    def checkout(self) -> CheckoutService:
        return CheckoutService(self.session, self.ctx.registry, self.ctx.notifier)
