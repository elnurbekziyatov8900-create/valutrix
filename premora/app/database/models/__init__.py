"""ORM models. Importing this package registers every table on ``Base.metadata``."""

from app.database.models.admin import AdminUser, AuditLog, BotSetting, DiscountCode
from app.database.models.advertisement import Advertisement
from app.database.models.base import Base, utcnow
from app.database.models.catalog import Product, ProductCategory, ProductVariant
from app.database.models.enums import (
    ActorType,
    DeliveryMethod,
    DiscountType,
    OrderStatus,
    PaymentMethod,
    PaymentPurpose,
    PaymentStatus,
    ReferralEventType,
    SenderType,
    TicketStatus,
    TransactionType,
)
from app.database.models.order import Order, OrderItem
from app.database.models.payment import Payment, Transaction
from app.database.models.referral import ReferralCampaign, ReferralEvent, ReferralSource
from app.database.models.support import SupportMessage, SupportTicket
from app.database.models.user import User

__all__ = [
    "ActorType",
    "AdminUser",
    "Advertisement",
    "AuditLog",
    "Base",
    "BotSetting",
    "DeliveryMethod",
    "DiscountCode",
    "DiscountType",
    "Order",
    "OrderItem",
    "OrderStatus",
    "Payment",
    "PaymentMethod",
    "PaymentPurpose",
    "PaymentStatus",
    "Product",
    "ProductCategory",
    "ProductVariant",
    "ReferralCampaign",
    "ReferralEvent",
    "ReferralEventType",
    "ReferralSource",
    "SenderType",
    "SupportMessage",
    "SupportTicket",
    "TicketStatus",
    "Transaction",
    "TransactionType",
    "User",
    "utcnow",
]
