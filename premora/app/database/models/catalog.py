from __future__ import annotations

from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import STARS_CURRENCY
from app.database.models.base import Base, TimestampMixin, enum_col
from app.database.models.enums import DeliveryMethod


class ProductCategory(TimestampMixin, Base):
    __tablename__ = "product_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(64))
    emoji: Mapped[str] = mapped_column(String(8), default="🛍", server_default="🛍")
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    products: Mapped[list[Product]] = relationship(back_populates="category", lazy="raise")


class Product(TimestampMixin, Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("product_categories.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(128))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    image_file_id: Mapped[str | None] = mapped_column(String(256))
    currency: Mapped[str] = mapped_column(String(8), default=STARS_CURRENCY, server_default=STARS_CURRENCY)
    delivery_method: Mapped[DeliveryMethod] = mapped_column(
        enum_col(DeliveryMethod), default=DeliveryMethod.MANUAL, server_default=DeliveryMethod.MANUAL.value
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", index=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    category: Mapped[ProductCategory] = relationship(back_populates="products", lazy="raise")
    variants: Mapped[list[ProductVariant]] = relationship(
        back_populates="product",
        lazy="raise",
        order_by="ProductVariant.sort_order, ProductVariant.price",
        cascade="all, delete-orphan",
    )

    @property
    def is_available(self) -> bool:
        return self.is_active and not self.is_archived


class ProductVariant(TimestampMixin, Base):
    """A purchasable option of a product, e.g. *Telegram Premium — 3 months*."""

    __tablename__ = "product_variants"
    __table_args__ = (
        UniqueConstraint("product_id", "name"),
        CheckConstraint("price > 0", name="price_positive"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("stock IS NULL OR stock >= 0", name="stock_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    quantity: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    price: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(8), default=STARS_CURRENCY, server_default=STARS_CURRENCY)
    stock: Mapped[int | None] = mapped_column(Integer)  # None = unlimited
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # Provider-specific delivery data, e.g. {"month_count": 3, "star_count": 1000} or {"gift_id": "..."}
    fulfillment_data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")

    product: Mapped[Product] = relationship(back_populates="variants", lazy="raise")

    @property
    def in_stock(self) -> bool:
        return self.stock is None or self.stock > 0
