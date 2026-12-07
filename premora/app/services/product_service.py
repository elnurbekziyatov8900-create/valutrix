"""Catalog queries for shoppers and catalog management for admins."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import DeliveryMethod, Product, ProductCategory, ProductVariant
from app.database.repositories import CatalogRepository
from app.services.audit_service import AuditService
from app.services.errors import NotFoundError, ProductUnavailableError, ValidationError

# Bot API giftPremiumSubscription: fixed Stars cost per subscription length.
PREMIUM_GIFT_STAR_COST: dict[int, int] = {3: 1000, 6: 1500, 12: 2500}
MAX_PRICE = 1_000_000
GIFTS_DESCRIPTION = "Official Telegram gifts, sent directly to your profile by PREMORA."


@dataclass(slots=True, frozen=True)
class TelegramGiftInfo:
    gift_id: str
    star_count: int
    emoji: str
    thumb_file_id: str | None = None


@dataclass(slots=True)
class GiftSync:
    product: Product
    created: list[ProductVariant]
    updated: int
    raised: list[ProductVariant] = field(default_factory=list)


@dataclass(slots=True, frozen=True)
class Package:
    """One standard package of a product the shop sells for Stars it pays (or spends) itself."""

    key: int  # months for Premium, Stars for Stars
    name: str
    quantity: int
    star_cost: int
    fulfillment_data: dict[str, Any]


@dataclass(slots=True, frozen=True)
class PackageSpec:
    category_slug: str
    delivery_method: DeliveryMethod
    product_name: str
    description: str
    packages: tuple[Package, ...]
    key: Callable[[ProductVariant], int]  # which package a variant is
    star_cost: Callable[[ProductVariant], int]  # what a variant costs in Stars (0 = unknown)


@dataclass(slots=True)
class PackageSync:
    product: Product
    created: list[ProductVariant]
    raised: list[ProductVariant]


def gift_price(star_count: int, *, star_price: int, markup_percent: int) -> int:
    """So'm price of a gift: its Stars at our cost per Star, plus the markup, rounded up to 100 so'm."""
    hundredths = star_count * star_price * (100 + markup_percent)
    return -(-hundredths // 10_000) * 100


def validate_fulfillment_data(method: DeliveryMethod, data: dict[str, Any]) -> dict[str, Any]:
    if method is DeliveryMethod.TELEGRAM_PREMIUM_GIFT:
        months = int(data.get("month_count", 0))
        if months not in PREMIUM_GIFT_STAR_COST:
            raise ValidationError("month_count must be 3, 6 or 12", i18n_key="admin.error.premium_months")
        return {"month_count": months, "star_count": PREMIUM_GIFT_STAR_COST[months]}
    if method is DeliveryMethod.TELEGRAM_GIFT:
        gift_id = str(data.get("gift_id", "")).strip()
        if not gift_id:
            raise ValidationError("gift_id required", i18n_key="admin.error.gift_id")
        clean: dict[str, Any] = {"gift_id": gift_id}
        if data.get("star_count"):
            clean["star_count"] = int(data["star_count"])
        return clean
    return {}


class ProductService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = CatalogRepository(session)

    # --- shopper side ---------------------------------------------------------
    async def list_categories(self) -> list[ProductCategory]:
        return await self.repo.list_categories()

    async def get_category_by_slug(self, slug: str) -> ProductCategory | None:
        category = await self.repo.get_category_by_slug(slug)
        return category if category and category.is_active else None

    async def list_products(self, category_id: int | None = None) -> list[Product]:
        products = await self.repo.list_products(category_id)
        return [p for p in products if any(v.is_active for v in p.variants)]

    async def get_available_product(self, product_id: int) -> Product:
        product = await self.repo.get_product(product_id)
        if product is None or not product.is_available or not product.category.is_active:
            raise ProductUnavailableError("product")
        return product

    @staticmethod
    def visible_variants(product: Product) -> list[ProductVariant]:
        return [v for v in product.variants if v.is_active]

    async def get_purchasable_variant(self, variant_id: int, *, for_update: bool = False) -> ProductVariant:
        variant = await self.repo.get_variant(variant_id, for_update=for_update)
        if (
            variant is None
            or not variant.is_active
            or not variant.product.is_available
            or not variant.product.category.is_active
        ):
            raise ProductUnavailableError("variant")
        if not variant.in_stock:
            raise ProductUnavailableError("stock", i18n_key="error.out_of_stock")
        return variant

    # --- admin side -------------------------------------------------------------
    async def admin_list_categories(self) -> list[ProductCategory]:
        return await self.repo.list_categories(only_active=False)

    async def admin_list_products(self, category_id: int) -> list[Product]:
        return await self.repo.list_products(category_id, only_available=False)

    async def admin_get_product(self, product_id: int) -> Product:
        product = await self.repo.get_product(product_id)
        if product is None or product.is_archived:
            raise NotFoundError("product")
        return product

    async def admin_get_variant(self, variant_id: int) -> ProductVariant:
        variant = await self.repo.get_variant(variant_id)
        if variant is None:
            raise NotFoundError("variant")
        return variant

    async def create_product(
        self,
        *,
        category_id: int,
        name: str,
        description: str,
        delivery_method: DeliveryMethod,
        actor_id: int,
    ) -> Product:
        if await self.repo.get_category(category_id) is None:
            raise NotFoundError("category")
        name = name.strip()
        if not 1 <= len(name) <= 128:
            raise ValidationError("name", i18n_key="admin.error.name_length")
        product = Product(
            category_id=category_id,
            name=name,
            description=description.strip()[:3000],
            delivery_method=delivery_method,
        )
        self.session.add(product)
        await self.session.flush()
        AuditService(self.session).record(
            "product.create",
            actor_id=actor_id,
            entity_type="product",
            entity_id=product.id,
            details={"name": name, "delivery_method": delivery_method.value},
        )
        await self.session.commit()
        return product

    async def update_product(self, product_id: int, *, actor_id: int, **fields: Any) -> Product:
        product = await self.admin_get_product(product_id)
        allowed = {"name", "description", "image_file_id", "delivery_method", "sort_order"}
        changes: dict[str, Any] = {}
        for key, value in fields.items():
            if key not in allowed:
                raise ValidationError(f"field {key}")
            if key == "name":
                value = str(value).strip()
                if not 1 <= len(value) <= 128:
                    raise ValidationError("name", i18n_key="admin.error.name_length")
            if key == "description":
                value = str(value).strip()[:3000]
            setattr(product, key, value)
            changes[key] = value if key != "image_file_id" else "updated"
        AuditService(self.session).record(
            "product.update", actor_id=actor_id, entity_type="product", entity_id=product_id, details=changes
        )
        await self.session.commit()
        return product

    async def toggle_product(self, product_id: int, *, actor_id: int) -> Product:
        product = await self.admin_get_product(product_id)
        product.is_active = not product.is_active
        AuditService(self.session).record(
            "product.toggle",
            actor_id=actor_id,
            entity_type="product",
            entity_id=product_id,
            details={"is_active": product.is_active},
        )
        await self.session.commit()
        return product

    async def delete_product(self, product_id: int, *, actor_id: int) -> None:
        """Soft delete: past orders keep their snapshot, the product disappears from the shop."""
        product = await self.admin_get_product(product_id)
        product.is_archived = True
        product.is_active = False
        AuditService(self.session).record(
            "product.delete",
            actor_id=actor_id,
            entity_type="product",
            entity_id=product_id,
            details={"name": product.name},
        )
        await self.session.commit()

    async def add_variant(
        self,
        product_id: int,
        *,
        name: str,
        quantity: int,
        price: int,
        fulfillment_data: dict[str, Any] | None,
        actor_id: int,
    ) -> ProductVariant:
        product = await self.admin_get_product(product_id)
        name = name.strip()
        if not 1 <= len(name) <= 64:
            raise ValidationError("name", i18n_key="admin.error.name_length")
        if not 0 < quantity <= 1_000_000:
            raise ValidationError("quantity", i18n_key="admin.error.bad_number")
        self._check_price(price)
        if any(v.name.lower() == name.lower() for v in product.variants):
            raise ValidationError("exists", i18n_key="admin.error.variant_exists")
        data = validate_fulfillment_data(product.delivery_method, fulfillment_data or {})
        variant = ProductVariant(
            product_id=product.id,
            name=name,
            quantity=quantity,
            price=price,
            currency=product.currency,
            fulfillment_data=data,
            sort_order=len(product.variants),
        )
        self.session.add(variant)
        await self.session.flush()
        AuditService(self.session).record(
            "variant.create",
            actor_id=actor_id,
            entity_type="product_variant",
            entity_id=variant.id,
            details={"product_id": product.id, "name": name, "price": price, "data": data},
        )
        await self.session.commit()
        return variant

    async def update_variant_price(self, variant_id: int, price: int, *, actor_id: int) -> ProductVariant:
        self._check_price(price)
        variant = await self.admin_get_variant(variant_id)
        old = variant.price
        variant.price = price
        AuditService(self.session).record(
            "variant.price",
            actor_id=actor_id,
            entity_type="product_variant",
            entity_id=variant_id,
            details={"old": old, "new": price},
        )
        await self.session.commit()
        return variant

    async def set_variant_stock(self, variant_id: int, stock: int | None, *, actor_id: int) -> ProductVariant:
        if stock is not None and stock < 0:
            raise ValidationError("stock", i18n_key="admin.error.bad_number")
        variant = await self.admin_get_variant(variant_id)
        variant.stock = stock
        AuditService(self.session).record(
            "variant.stock",
            actor_id=actor_id,
            entity_type="product_variant",
            entity_id=variant_id,
            details={"stock": stock},
        )
        await self.session.commit()
        return variant

    async def toggle_variant(self, variant_id: int, *, actor_id: int) -> ProductVariant:
        variant = await self.admin_get_variant(variant_id)
        variant.is_active = not variant.is_active
        AuditService(self.session).record(
            "variant.toggle",
            actor_id=actor_id,
            entity_type="product_variant",
            entity_id=variant_id,
            details={"is_active": variant.is_active},
        )
        await self.session.commit()
        return variant

    async def delete_variant(self, variant_id: int, *, actor_id: int) -> int:
        variant = await self.admin_get_variant(variant_id)
        product_id = variant.product_id
        await self.session.delete(variant)
        AuditService(self.session).record(
            "variant.delete",
            actor_id=actor_id,
            entity_type="product_variant",
            entity_id=variant_id,
            details={"product_id": product_id, "name": variant.name},
        )
        await self.session.commit()
        return product_id

    async def sync_telegram_gifts(
        self, gifts: list[TelegramGiftInfo], *, star_price: int, markup_percent: int, actor_id: int
    ) -> GiftSync:
        """Mirror the gifts the bot can send now as variants of one 'Telegram Gifts' product.

        New gifts get a price from their Stars cost; an existing price is kept unless it is below
        that cost, and gifts that can no longer be sent are hidden.
        """
        category = await self.repo.get_category_by_slug("gifts")
        if category is None:
            raise NotFoundError("gifts category")
        product = await self.gift_product(category.id)
        if product is None:
            product = Product(
                category_id=category.id,
                name="Telegram Gifts",
                description=GIFTS_DESCRIPTION,
                delivery_method=DeliveryMethod.TELEGRAM_GIFT,
            )
            self.session.add(product)
            await self.session.flush()
            product = await self.admin_get_product(product.id)

        by_gift = {str(v.fulfillment_data.get("gift_id")): v for v in product.variants}
        names = {v.name for v in product.variants}
        created: list[ProductVariant] = []
        raised: list[ProductVariant] = []
        updated = 0
        for index, gift in enumerate(sorted(gifts, key=lambda g: g.star_count)):
            price = gift_price(gift.star_count, star_price=star_price, markup_percent=markup_percent)
            data: dict[str, Any] = {"gift_id": gift.gift_id, "star_count": gift.star_count}
            if gift.thumb_file_id:
                data["thumb_file_id"] = gift.thumb_file_id
            existing = by_gift.get(gift.gift_id)
            if existing is None:
                name = f"{gift.emoji} {gift.star_count}⭐"
                if name in names:
                    name = f"{name} #{gift.gift_id[-4:]}"
                names.add(name)
                variant = ProductVariant(
                    product_id=product.id,
                    name=name[:64],
                    quantity=1,
                    price=price,
                    fulfillment_data=data,
                    sort_order=index,
                )
                self.session.add(variant)
                created.append(variant)
            else:
                merged = {**existing.fulfillment_data, **data}
                if "thumb_file_id" not in data:
                    merged.pop("thumb_file_id", None)
                existing.fulfillment_data = merged
                existing.is_active = True
                if existing.price < gift.star_count * star_price:  # never sell below what it costs us
                    existing.price = price
                    raised.append(existing)
                updated += 1
        live_ids = {g.gift_id for g in gifts}
        for gift_id, variant in by_gift.items():
            if gift_id not in live_ids:
                variant.is_active = False
        AuditService(self.session).record(
            "product.gifts_sync",
            actor_id=actor_id,
            entity_type="product",
            entity_id=product.id,
            details={"created": len(created), "updated": updated},
        )
        await self.session.commit()
        return GiftSync(product, created, updated, raised)

    async def sync_packages(
        self, spec: PackageSpec, *, star_price: int, markup_percent: int, actor_id: int, create: bool
    ) -> PackageSync | None:
        """Keep a Stars-cost product priced: no variant sells below what it costs in Stars.

        With ``create`` (an admin's press) the product and any missing standard package are added;
        a background run only fixes prices, so a package an admin removed stays removed.
        Returns ``None`` when the product does not exist and ``create`` is off.
        """
        category = await self.repo.get_category_by_slug(spec.category_slug)
        if category is None:
            raise NotFoundError(f"{spec.category_slug} category")
        products = await self.repo.list_products(category.id, only_available=False)
        product = next((p for p in products if p.delivery_method is spec.delivery_method), None)
        if product is None:
            if not create:
                return None
            product = Product(
                category_id=category.id,
                name=spec.product_name,
                description=spec.description,
                delivery_method=spec.delivery_method,
            )
            self.session.add(product)
            await self.session.flush()
            product = await self.admin_get_product(product.id)

        def price_for(stars: int) -> int:
            return gift_price(stars, star_price=star_price, markup_percent=markup_percent)

        stmt = (
            select(ProductVariant)
            .where(ProductVariant.product_id == product.id)
            .execution_options(populate_existing=True)
        )
        variants = list((await self.session.execute(stmt)).scalars())
        raised: list[ProductVariant] = []
        for variant in variants:
            cost = spec.star_cost(variant)
            if cost and variant.price < cost * star_price:
                variant.price = price_for(cost)
                raised.append(variant)
        created: list[ProductVariant] = []
        if create:
            have = {spec.key(v) for v in variants}
            names = {v.name for v in variants}
            for index, package in enumerate(spec.packages):
                if package.key in have or package.name in names:
                    continue
                variant = ProductVariant(
                    product_id=product.id,
                    name=package.name,
                    quantity=package.quantity,
                    price=price_for(package.star_cost),
                    fulfillment_data=dict(package.fulfillment_data),
                    sort_order=index,
                )
                self.session.add(variant)
                created.append(variant)
        if created or raised:
            AuditService(self.session).record(
                "product.packages_sync",
                actor_id=actor_id,
                entity_type="product",
                entity_id=product.id,
                details={"created": len(created), "raised": [v.id for v in raised]},
            )
        await self.session.commit()
        return PackageSync(product, created, raised)

    async def gift_product(self, category_id: int | None = None) -> Product | None:
        """The product that holds Telegram's gifts, once an admin has synced them."""
        if category_id is None:
            category = await self.repo.get_category_by_slug("gifts")
            if category is None:
                return None
            category_id = category.id
        products = await self.repo.list_products(category_id, only_available=False)
        return next((p for p in products if p.delivery_method is DeliveryMethod.TELEGRAM_GIFT), None)

    @staticmethod
    def _check_price(price: int) -> None:
        if not 0 < price <= MAX_PRICE:
            raise ValidationError("price", i18n_key="admin.error.bad_price")
