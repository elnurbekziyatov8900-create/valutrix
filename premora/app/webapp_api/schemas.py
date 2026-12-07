"""JSON shapes returned by the Mini App API (plain dicts; the frontend mirrors them in TypeScript)."""

from __future__ import annotations

from typing import Any

from app.config import SHOP_CURRENCY, Settings
from app.database.models import Order, OrderStatus, Product, ProductCategory, User

TOPUP_PRESETS = [20_000, 50_000, 100_000, 200_000, 500_000]


def enabled_topup_methods(settings: Settings, values: dict[str, Any]) -> list[str]:
    """Top-up methods the user may choose right now, in display order."""
    methods: list[str] = []
    if values.get("topup_cards"):
        methods.append("CARD_TRANSFER")
    if settings.payme_merchant_id and settings.payme_key:
        methods.append("PAYME")
    if settings.click_service_id and settings.click_merchant_id and settings.click_secret_key:
        methods.append("CLICK")
    return methods


def me_json(user: User, settings: Settings, values: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user.user_id,
        "first_name": user.first_name,
        "username": user.username,
        "language": user.language_code,
        "balance": user.balance,
        "currency": SHOP_CURRENCY,
        "bot_username": settings.bot_username,
        "topup": {
            "min": int(values["topup_min"]),
            "max": int(values["topup_max"]),
            "presets": TOPUP_PRESETS,
            "methods": enabled_topup_methods(settings, values),
        },
    }


def category_json(category: ProductCategory, products: list[Product]) -> dict[str, Any]:
    return {
        "slug": category.slug,
        "name": category.name,
        "emoji": category.emoji,
        "products": [
            {
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "delivery": p.delivery_method.value,
                "variants": [
                    {
                        "id": v.id,
                        "name": v.name,
                        "quantity": v.quantity,
                        "price": v.price,
                        "popular": bool((v.fulfillment_data or {}).get("popular", False)),
                    }
                    for v in sorted(p.variants, key=lambda v: (v.sort_order, v.price, v.id))
                    if v.is_active and v.in_stock
                ],
            }
            for p in products
        ],
    }


CUSTOMER_STATUS = {
    OrderStatus.PENDING: "pending",
    OrderStatus.WAITING_FOR_PAYMENT: "pending",
    OrderStatus.PAID: "processing",
    OrderStatus.PROCESSING: "processing",
    OrderStatus.FAILED: "processing",  # an operator finishes it; the customer just waits
    OrderStatus.DELIVERED: "delivered",
    OrderStatus.CANCELLED: "cancelled",
    OrderStatus.REFUNDED: "refunded",
}


def _iso(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def order_json(order: Order) -> dict[str, Any]:
    item = order.item
    is_gift = order.recipient_user_id != order.user_id
    return {
        "id": order.public_id,
        "status": CUSTOMER_STATUS[order.status],
        "product": item.product_name,
        "variant": item.variant_name,
        "quantity": item.quantity,
        "subtotal": order.subtotal_amount,
        "discount": order.discount_amount,
        "total": order.total_amount,
        "recipient": f"@{order.recipient_username}" if is_gift and order.recipient_username else None,
        "created_at": _iso(order.created_at),
        "paid_at": _iso(order.paid_at),
        "delivered_at": _iso(order.delivered_at),
    }
