"""Domain enumerations stored as VARCHAR (non-native enums keep migrations simple)."""

from __future__ import annotations

from enum import StrEnum


class OrderStatus(StrEnum):
    PENDING = "PENDING"
    WAITING_FOR_PAYMENT = "WAITING_FOR_PAYMENT"
    PAID = "PAID"
    PROCESSING = "PROCESSING"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    REFUNDED = "REFUNDED"


OPEN_ORDER_STATUSES = frozenset({OrderStatus.PENDING, OrderStatus.WAITING_FOR_PAYMENT})
ACTIVE_ORDER_STATUSES = frozenset(
    {
        OrderStatus.PENDING,
        OrderStatus.WAITING_FOR_PAYMENT,
        OrderStatus.PAID,
        OrderStatus.PROCESSING,
        OrderStatus.FAILED,
    }
)
COMPLETED_ORDER_STATUSES = frozenset({OrderStatus.DELIVERED, OrderStatus.REFUNDED})
CANCELLED_ORDER_STATUSES = frozenset({OrderStatus.CANCELLED})
# Orders whose money we currently hold (count as revenue).
REVENUE_ORDER_STATUSES = frozenset(
    {OrderStatus.PAID, OrderStatus.PROCESSING, OrderStatus.DELIVERED, OrderStatus.FAILED}
)


class PaymentMethod(StrEnum):
    TELEGRAM_STARS = "TELEGRAM_STARS"  # legacy Stars invoices (refunds only)
    WALLET = "WALLET"
    CARD_TRANSFER = "CARD_TRANSFER"  # card-to-card transfer confirmed by an admin
    PAYME = "PAYME"
    CLICK = "CLICK"
    CLICK_QR = "CLICK_QR"  # paid to the shop's Click QR, confirmed by an admin


class PaymentPurpose(StrEnum):
    ORDER = "ORDER"
    WALLET_TOPUP = "WALLET_TOPUP"


class PaymentStatus(StrEnum):
    PENDING = "PENDING"
    SUCCEEDED = "SUCCEEDED"
    CANCELLED = "CANCELLED"
    REFUNDED = "REFUNDED"
    FAILED = "FAILED"


class TransactionType(StrEnum):
    TOPUP = "TOPUP"  # money paid into the wallet
    PURCHASE = "PURCHASE"  # order paid from the wallet
    STARS_PAYMENT = "STARS_PAYMENT"  # order paid directly with a Stars invoice
    REFUND = "REFUND"  # money returned (to Stars or wallet)
    ADJUSTMENT = "ADJUSTMENT"  # manual admin correction / auto credit


class DeliveryMethod(StrEnum):
    MANUAL = "MANUAL"
    TELEGRAM_PREMIUM_GIFT = "TELEGRAM_PREMIUM_GIFT"  # Bot API giftPremiumSubscription
    TELEGRAM_GIFT = "TELEGRAM_GIFT"  # Bot API sendGift


class ReferralEventType(StrEnum):
    REGISTERED = "REGISTERED"
    REVISIT = "REVISIT"
    UNKNOWN_SOURCE = "UNKNOWN_SOURCE"
    PURCHASE = "PURCHASE"


class TicketStatus(StrEnum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class SenderType(StrEnum):
    USER = "USER"
    ADMIN = "ADMIN"
    SYSTEM = "SYSTEM"


class DiscountType(StrEnum):
    PERCENT = "PERCENT"
    FIXED = "FIXED"


class ActorType(StrEnum):
    ADMIN = "ADMIN"
    USER = "USER"
    SYSTEM = "SYSTEM"
