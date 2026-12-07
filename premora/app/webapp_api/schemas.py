"""JSON shapes returned by the Mini App API (plain dicts; the frontend mirrors them in TypeScript)."""

from __future__ import annotations

from typing import Any

from app.config import SHOP_CURRENCY, Settings
from app.database.models import Order, OrderStatus, Product, ProductCategory, User
from app.i18n import Translator
from app.services.catalog_sync import PREMIUM, STARS
from app.services.product_service import GIFTS_DESCRIPTION

TOPUP_PRESETS = [20_000, 50_000, 100_000, 200_000, 500_000]


def me_json(user: User, settings: Settings, values: dict[str, Any], methods: list[str]) -> dict[str, Any]:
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
            "methods": methods,
        },
    }


# Telegram gift pictures, proxied by the Mini App API (see routes.gift_image).
GIFT_IMAGE_URL = "/api/app/gifts/{id}/image"

# Descriptions the shop writes itself (now and in earlier versions) are shown in the customer's
# language; a description an admin typed is shown as written.
STANDARD_DESCRIPTIONS: dict[str, str] = {
    PREMIUM.description: "product.premium_description",
    "Official Telegram Premium subscription, gifted to your account by the bot.": (
        "product.premium_description"
    ),
    STARS.description: "product.stars_description",
    "Stars delivered manually by our team (usually within minutes).": "product.stars_description",
    GIFTS_DESCRIPTION: "product.gifts_description",
}


def product_description(product: Product, t: Translator) -> str | None:
    key = STANDARD_DESCRIPTIONS.get(product.description or "")
    return t(key) if key else product.description


def category_json(category: ProductCategory, products: list[Product], t: Translator) -> dict[str, Any]:
    return {
        "slug": category.slug,
        "name": category.name,
        "emoji": category.emoji,
        "products": [
            {
                "id": p.id,
                "name": p.name,
                "description": product_description(p, t),
                "delivery": p.delivery_method.value,
                "variants": [
                    {
                        "id": v.id,
                        "name": v.name,
                        "quantity": v.quantity,
                        "price": v.price,
                        "popular": bool((v.fulfillment_data or {}).get("popular", False)),
                        "image": GIFT_IMAGE_URL.format(id=v.id)
                        if (v.fulfillment_data or {}).get("thumb_file_id")
                        else None,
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
