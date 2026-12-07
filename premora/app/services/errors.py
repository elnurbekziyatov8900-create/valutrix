"""Domain errors. Each carries an i18n key so handlers can show a friendly, translated message."""

from __future__ import annotations

from typing import Any


class PremoraError(Exception):
    i18n_key = "error.generic"

    def __init__(self, message: str = "", *, i18n_key: str | None = None, **params: Any) -> None:
        super().__init__(message or self.__class__.__name__)
        if i18n_key:
            self.i18n_key = i18n_key
        self.params = params


class NotFoundError(PremoraError):
    i18n_key = "error.not_found"


class ProductUnavailableError(PremoraError):
    i18n_key = "error.product_unavailable"


class OrderStateError(PremoraError):
    i18n_key = "error.order_state"


class OrderExpiredError(PremoraError):
    i18n_key = "error.order_expired"


class TooManyOpenOrdersError(PremoraError):
    i18n_key = "error.too_many_orders"


class InsufficientBalanceError(PremoraError):
    i18n_key = "error.insufficient_balance"


class DiscountError(PremoraError):
    i18n_key = "error.discount_invalid"


class PaymentVerificationError(PremoraError):
    i18n_key = "error.payment_verification"


class RefundError(PremoraError):
    i18n_key = "error.refund_failed"


class ValidationError(PremoraError):
    i18n_key = "error.validation"


class SalesDisabledError(PremoraError):
    i18n_key = "error.sales_disabled"
