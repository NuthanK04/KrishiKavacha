from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo


def utcnow() -> datetime:
    return datetime.now(UTC)


def today_in(tz: ZoneInfo | str) -> date:
    zone = ZoneInfo(tz) if isinstance(tz, str) else tz
    return datetime.now(zone).date()


@dataclass(frozen=True)
class Freshness:
    price_date: date
    age_days: int
    is_today: bool
    is_stale: bool

    @property
    def label(self) -> str:
        if self.is_today:
            return "today"
        if self.age_days == 1:
            return "yesterday"
        return f"{self.age_days} days old"


def freshness(price_date: date, today: date, stale_after_days: int) -> Freshness:
    age = (today - price_date).days
    return Freshness(
        price_date=price_date,
        age_days=age,
        is_today=age == 0,
        is_stale=age >= stale_after_days,
    )


_SOURCE_DATE_FORMATS = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d-%b-%Y", "%d %b %Y")


def parse_source_date(value: str) -> date:
    text = value.strip()
    for fmt in _SOURCE_DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unrecognized date format: {value!r}")
