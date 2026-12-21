from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.common import Num


class Freshness(BaseModel):
    age_days: int
    is_today: bool
    is_stale: bool
    label: str


class PriceOut(BaseModel):
    id: int
    market_id: int
    market_name: str
    district_name: str
    state_name: str
    commodity_id: int
    commodity_name: str
    commodity_kannada_name: str | None
    commodity_hindi_name: str | None
    category: str
    variety: str
    grade: str
    minimum_price: Num | None
    maximum_price: Num | None
    modal_price: Num
    original_unit: str
    normalized_unit: str
    minimum_price_per_kg: Num | None
    maximum_price_per_kg: Num | None
    modal_price_per_kg: Num
    price_date: date
    source: str
    retrieved_at: datetime
    is_demo: bool
    freshness: Freshness
    previous_modal_price_per_kg: Num | None = None
    previous_price_date: date | None = None
    change_percent: Num | None = None
    trend: Literal["up", "down", "flat", "unknown"] = "unknown"


class PricePage(BaseModel):
    items: list[PriceOut]
    total: int
    page: int
    page_size: int
    data_as_of: date | None
    disclaimer: str


class HistoryPoint(BaseModel):
    price_date: date
    minimum_price_per_kg: Num | None
    maximum_price_per_kg: Num | None
    modal_price_per_kg: Num
    source: str
    is_demo: bool


class HistorySeries(BaseModel):
    variety: str
    grade: str
    points: list[HistoryPoint]


class PriceHistory(BaseModel):
    market_id: int
    market_name: str
    commodity_id: int
    commodity_name: str
    start_date: date
    end_date: date
    series: list[HistorySeries]
    note: str


class TrendPoint(BaseModel):
    price_date: date
    modal_price_per_kg: Num


class MonthlyAverage(BaseModel):
    month: int
    average_modal_price_per_kg: Num
    observations: int


class PriceTrend(BaseModel):
    market_id: int
    commodity_id: int
    period_days: int
    start_date: date
    end_date: date
    observations: int
    missing_days: int
    first_price: Num | None
    last_price: Num | None
    change_percent: Num | None
    minimum: Num | None
    maximum: Num | None
    average: Num | None
    volatility_percent: Num | None
    points: list[TrendPoint]
    seasonal_monthly: list[MonthlyAverage]
    sufficient_data: bool
    note: str


class PriceSummary(BaseModel):
    latest_price_date: date | None
    markets_with_data: int
    commodities_with_data: int
    price_records: int
    official_records: int
    demo_records: int
    last_ingestion_at: datetime | None
    last_ingestion_status: str | None
    is_stale: bool
    stale_after_days: int
