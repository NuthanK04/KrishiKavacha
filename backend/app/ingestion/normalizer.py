"""Turns a RawPriceRecord into typed, unit-normalized values."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from app.integrations.government.base import RawPriceRecord
from app.utils.date_utils import parse_source_date
from app.utils.price_converter import (
    NORMALIZED_UNIT,
    UnsupportedUnitError,
    canonical_unit,
    to_per_kg,
)


class RejectedRecordError(ValueError):
    """The record cannot be stored; the message is the rejection reason."""


@dataclass(frozen=True)
class NormalizedPrice:
    state: str
    district: str
    market: str
    commodity: str
    variety: str
    grade: str
    price_date: date
    minimum_price: Decimal | None
    maximum_price: Decimal | None
    modal_price: Decimal
    original_unit: str
    normalized_unit: str
    minimum_price_per_kg: Decimal | None
    maximum_price_per_kg: Decimal | None
    modal_price_per_kg: Decimal
    source: str
    source_record_identifier: str | None


def clean_name(value: str) -> str:
    return " ".join(value.split())


def _decimal(value: str, field: str, *, required: bool) -> Decimal | None:
    text = value.replace(",", "").strip()
    if text in {"", "-", "NA", "N/A", "nan", "NR"}:
        if required:
            raise RejectedRecordError(f"missing {field}")
        return None
    try:
        number = Decimal(text)
    except InvalidOperation as exc:
        raise RejectedRecordError(f"non-numeric {field}: {value!r}") from exc
    if not number.is_finite():
        raise RejectedRecordError(f"non-finite {field}")
    return number.quantize(Decimal("0.01"))


def normalize(raw: RawPriceRecord) -> NormalizedPrice:
    for field in ("state", "district", "market", "commodity"):
        if not getattr(raw, field).strip():
            raise RejectedRecordError(f"missing {field}")
    if not raw.arrival_date.strip():
        raise RejectedRecordError("missing arrival_date")
    try:
        price_date = parse_source_date(raw.arrival_date)
    except ValueError as exc:
        raise RejectedRecordError(str(exc)) from exc
    try:
        unit = canonical_unit(raw.unit)
    except UnsupportedUnitError as exc:
        raise RejectedRecordError(str(exc)) from exc

    modal = _decimal(raw.modal_price, "modal_price", required=True)
    minimum = _decimal(raw.min_price, "min_price", required=False)
    maximum = _decimal(raw.max_price, "max_price", required=False)
    assert modal is not None  # noqa: S101 - required=True guarantees this

    return NormalizedPrice(
        state=clean_name(raw.state),
        district=clean_name(raw.district),
        market=clean_name(raw.market),
        commodity=clean_name(raw.commodity),
        variety=clean_name(raw.variety),
        grade=clean_name(raw.grade),
        price_date=price_date,
        minimum_price=minimum,
        maximum_price=maximum,
        modal_price=modal,
        original_unit=unit,
        normalized_unit=NORMALIZED_UNIT,
        minimum_price_per_kg=to_per_kg(minimum, unit),
        maximum_price_per_kg=to_per_kg(maximum, unit),
        modal_price_per_kg=to_per_kg(modal, unit),  # type: ignore[arg-type]
        source=raw.source,
        source_record_identifier=raw.source_record_identifier,
    )
