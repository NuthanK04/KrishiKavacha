"""Common shape for price records coming from any official source."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class RawPriceRecord:
    """A record exactly as the source gave it (strings), before normalization."""

    state: str
    district: str
    market: str
    commodity: str
    variety: str
    grade: str
    arrival_date: str
    min_price: str
    max_price: str
    modal_price: str
    unit: str
    source: str
    source_record_identifier: str | None = None


class PriceSource(Protocol):
    name: str

    def fetch(self) -> Iterator[RawPriceRecord]: ...


def field_key(name: str) -> str:
    """Normalize a source field name: 'Min_x0020_Price', 'Min Price (Rs./Quintal)' -> 'minprice'."""
    name = name.replace("_x0020_", " ")
    name = re.sub(r"\(.*?\)", "", name)
    return re.sub(r"[^a-z0-9]", "", name.lower())


# Normalized field key -> RawPriceRecord attribute
FIELD_MAP: dict[str, str] = {
    "state": "state",
    "statename": "state",
    "district": "district",
    "districtname": "district",
    "market": "market",
    "marketname": "market",
    "apmc": "market",
    "commodity": "commodity",
    "commodityname": "commodity",
    "variety": "variety",
    "grade": "grade",
    "arrivaldate": "arrival_date",
    "pricedate": "arrival_date",
    "reporteddate": "arrival_date",
    "date": "arrival_date",
    "minprice": "min_price",
    "minimumprice": "min_price",
    "maxprice": "max_price",
    "maximumprice": "max_price",
    "modalprice": "modal_price",
}


def map_record(
    row: Mapping[str, Any], *, source: str, default_unit: str, default_state: str | None = None
) -> RawPriceRecord:
    values: dict[str, str] = {}
    for key, value in row.items():
        attr = FIELD_MAP.get(field_key(str(key)))
        if attr and attr not in values:
            values[attr] = "" if value is None else str(value).strip()
    state = values.get("state") or default_state or ""
    identifier = "|".join(
        values.get(k, "") for k in ("market", "commodity", "variety", "grade", "arrival_date")
    )
    return RawPriceRecord(
        state=state,
        district=values.get("district", ""),
        market=values.get("market", ""),
        commodity=values.get("commodity", ""),
        variety=values.get("variety", ""),
        grade=values.get("grade", ""),
        arrival_date=values.get("arrival_date", ""),
        min_price=values.get("min_price", ""),
        max_price=values.get("max_price", ""),
        modal_price=values.get("modal_price", ""),
        unit=default_unit,
        source=source,
        source_record_identifier=identifier[:128],
    )
