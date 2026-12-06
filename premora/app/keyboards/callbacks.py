"""Typed, validated callback data (aiogram parses & validates via pydantic; max 64 bytes)."""

from __future__ import annotations

from aiogram.filters.callback_data import CallbackData


class NavCB(CallbackData, prefix="nav"):
    action: str  # home | all | about | lang


class CategoryCB(CallbackData, prefix="cat"):
    category_id: int


class ProductCB(CallbackData, prefix="prd"):
    product_id: int


class VariantCB(CallbackData, prefix="var"):
    variant_id: int


class BuyCB(CallbackData, prefix="buy"):
    variant_id: int


class OrderCB(CallbackData, prefix="ord"):
    # view | stars | wallet | cancel | promo | unpromo | recip | recipme | support
    action: str
    order_id: str


class OrdersListCB(CallbackData, prefix="ols"):
    group: str
    page: int = 0


class WalletCB(CallbackData, prefix="wal"):
    action: str  # home | topup | amount | history
    amount: int = 0


class SupportCB(CallbackData, prefix="sup"):
    # new | pay | order | general | list | view | reply | close
    action: str
    ticket_id: int = 0
    order_id: str = ""
    payment: bool = False


class LangCB(CallbackData, prefix="lng"):
    code: str


class AdminCB(CallbackData, prefix="adm"):
    section: str
    action: str = ""
    id: int = 0
    page: int = 0
    extra: str = ""
