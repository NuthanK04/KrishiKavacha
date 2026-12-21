"""Business-rule validation for normalized price observations."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from app.ingestion.normalizer import NormalizedPrice, RejectedRecordError

# Generous upper bound (rupees per kg) that still catches unit errors, e.g. a
# per-quintal value mislabelled as per-kg for saffron-level prices is allowed,
# but obvious garbage like 10 crore per kg is not.
MAX_PRICE_PER_KG = Decimal("100000")
EARLIEST_DATE = date(2000, 1, 1)


def validate(price: NormalizedPrice, *, today: date) -> NormalizedPrice:
    if price.modal_price <= 0:
        raise RejectedRecordError("modal_price must be positive")
    for label, value in (("min_price", price.minimum_price), ("max_price", price.maximum_price)):
        if value is not None and value < 0:
            raise RejectedRecordError(f"{label} is negative")
    if price.minimum_price is not None and price.maximum_price is not None:
        if price.minimum_price > price.maximum_price:
            raise RejectedRecordError("min_price is greater than max_price")
        lo = price.minimum_price if price.minimum_price > 0 else None
        if (lo is not None and price.modal_price < lo) or price.modal_price > price.maximum_price:
            raise RejectedRecordError("modal_price is outside the min/max range")
    if price.modal_price_per_kg > MAX_PRICE_PER_KG:
        raise RejectedRecordError("price per kg is implausibly high (check the unit)")
    if price.price_date > today + timedelta(days=1):
        raise RejectedRecordError("price_date is in the future")
    if price.price_date < EARLIEST_DATE:
        raise RejectedRecordError("price_date is before 2000")
    return price
