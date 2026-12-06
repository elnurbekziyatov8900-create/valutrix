"""Fulfillment provider contract.

A provider either *really* delivers the product (and says DELIVERED only after the upstream API
confirmed it), hands the order to a human (MANUAL), or reports FAILED with a reason.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from app.database.models import DeliveryMethod, Order, OrderItem


class FulfillmentStatus(StrEnum):
    DELIVERED = "DELIVERED"
    MANUAL = "MANUAL"
    FAILED = "FAILED"


@dataclass(slots=True, frozen=True)
class FulfillmentResult:
    status: FulfillmentStatus
    detail: str = ""


class FulfillmentProvider(Protocol):
    method: DeliveryMethod

    async def deliver(self, order: Order, item: OrderItem) -> FulfillmentResult: ...
