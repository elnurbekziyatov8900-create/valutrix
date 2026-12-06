from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.database.models import Product, ProductCategory, ProductVariant
from app.database.repositories.base import BaseRepository


class CatalogRepository(BaseRepository):
    async def list_categories(self, *, only_active: bool = True) -> list[ProductCategory]:
        stmt = select(ProductCategory).order_by(ProductCategory.sort_order, ProductCategory.id)
        if only_active:
            stmt = stmt.where(ProductCategory.is_active.is_(True))
        return list((await self.session.execute(stmt)).scalars())

    async def get_category(self, category_id: int) -> ProductCategory | None:
        return await self.session.get(ProductCategory, category_id)

    async def get_category_by_slug(self, slug: str) -> ProductCategory | None:
        stmt = select(ProductCategory).where(ProductCategory.slug == slug)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_products(
        self, category_id: int | None = None, *, only_available: bool = True
    ) -> list[Product]:
        stmt = (
            select(Product)
            .options(selectinload(Product.variants), selectinload(Product.category))
            .where(Product.is_archived.is_(False))
            .order_by(Product.sort_order, Product.id)
        )
        if category_id is not None:
            stmt = stmt.where(Product.category_id == category_id)
        if only_available:
            stmt = stmt.join(Product.category).where(
                Product.is_active.is_(True), ProductCategory.is_active.is_(True)
            )
        return list((await self.session.execute(stmt)).scalars().unique())

    async def get_product(self, product_id: int) -> Product | None:
        stmt = (
            select(Product)
            .options(selectinload(Product.variants), selectinload(Product.category))
            .where(Product.id == product_id)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_variant(self, variant_id: int, *, for_update: bool = False) -> ProductVariant | None:
        stmt = (
            select(ProductVariant)
            .options(selectinload(ProductVariant.product).selectinload(Product.category))
            .where(ProductVariant.id == variant_id)
        )
        if for_update:
            stmt = stmt.with_for_update(of=ProductVariant).execution_options(populate_existing=True)
        return (await self.session.execute(stmt)).scalar_one_or_none()
