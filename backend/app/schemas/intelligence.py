from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import Num

NonNegative = Field(default=Decimal("0"), ge=0, le=Decimal("100000000"))


class SellingCosts(BaseModel):
    transportation_cost: Decimal = NonNegative
    commission_amount: Decimal = NonNegative
    commission_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    market_fees: Decimal = NonNegative
    other_costs: Decimal = NonNegative


class OfferCheckRequest(SellingCosts):
    commodity_id: int
    market_id: int
    variety: str | None = Field(default=None, max_length=120)
    grade: str | None = Field(default=None, max_length=60)
    quantity_kg: Decimal = Field(gt=0, le=Decimal("10000000"))
    offered_price_per_kg: Decimal = Field(gt=0, le=Decimal("100000"))
    save: bool = True


class ReferencePrice(BaseModel):
    market_price_id: int
    market_name: str
    variety: str
    grade: str
    modal_price_per_kg: Num
    minimum_price_per_kg: Num | None
    maximum_price_per_kg: Num | None
    price_date: date
    age_days: int
    is_stale: bool
    source: str
    is_demo: bool
    matched_on: list[str]


class HistoricalRange(BaseModel):
    days: int
    observations: int
    lowest_modal_per_kg: Num | None
    highest_modal_per_kg: Num | None
    average_modal_per_kg: Num | None


Assessment = Literal[
    "no_reference",
    "above_reference",
    "close_to_reference",
    "below_reference",
    "unusually_low",
]


class OfferCheckResponse(BaseModel):
    check_id: int | None
    assessment: Assessment
    reference: ReferencePrice | None
    historical_range: HistoricalRange | None
    quantity_kg: Num
    offered_price_per_kg: Num
    price_difference_per_kg: Num | None
    percentage_below_reference: Num | None
    gross_revenue_at_offer: Num
    gross_revenue_at_reference: Num | None
    gross_revenue_difference: Num | None
    total_selling_costs: Num
    estimated_net_at_market: Num | None
    estimated_net_difference: Num | None
    potential_additional_earnings: Num | None
    reasons: list[str]
    disclaimer: str


class NetEarningsRequest(SellingCosts):
    quantity_kg: Decimal = Field(gt=0, le=Decimal("10000000"))
    price_per_kg: Decimal = Field(gt=0, le=Decimal("100000"))


class NetEarningsResponse(BaseModel):
    gross_revenue: Num
    commission: Num
    total_costs: Num
    net_earnings: Num
    net_per_kg: Num
    breakdown: dict[str, Num]


class CandidateMarket(SellingCosts):
    market_id: int


class BestMarketRequest(BaseModel):
    commodity_id: int
    quantity_kg: Decimal = Field(gt=0, le=Decimal("10000000"))
    variety: str | None = Field(default=None, max_length=120)
    candidates: list[CandidateMarket] = Field(default_factory=list, max_length=30)
    # Used when no candidates are given: all markets with recent prices in this state.
    state_id: int | None = None
    max_price_age_days: int = Field(default=7, ge=1, le=60)

    @model_validator(mode="after")
    def _unique_candidates(self) -> BestMarketRequest:
        ids = [c.market_id for c in self.candidates]
        if len(ids) != len(set(ids)):
            raise ValueError("candidate markets must be unique")
        return self


class MarketOption(BaseModel):
    rank: int
    market_id: int
    market_name: str
    district_name: str
    variety: str
    reported_price_per_kg: Num
    price_date: date
    age_days: int
    is_stale: bool
    is_demo: bool
    distance_km: Num | None
    gross_revenue: Num
    transportation_cost: Num
    commission: Num
    market_fees: Num
    other_costs: Num
    estimated_net_earnings: Num
    costs_provided: bool
    explanation: str


class BestMarketResponse(BaseModel):
    commodity_id: int
    commodity_name: str
    quantity_kg: Num
    options: list[MarketOption]
    unavailable_market_ids: list[int]
    recommendation: str
    disclaimer: str


class AnomalyGroup(BaseModel):
    market_id: int
    market_name: str
    commodity_id: int
    commodity_name: str
    commodity_kannada_name: str | None = None
    commodity_hindi_name: str | None = None
    category: str = "other"
    unusually_low_checks: int
    total_checks: int
    median_percent_below: Num | None
    last_seen: datetime


class PriceSpike(BaseModel):
    market_id: int
    market_name: str
    commodity_id: int
    commodity_name: str
    commodity_kannada_name: str | None = None
    commodity_hindi_name: str | None = None
    category: str = "other"
    variety: str
    price_date: date
    modal_price_per_kg: Num
    previous_modal_price_per_kg: Num
    change_percent: Num


class AnomalyResponse(BaseModel):
    days: int
    offer_groups: list[AnomalyGroup]
    price_spikes: list[PriceSpike]
    note: str


class ForecastOut(BaseModel):
    market_id: int
    market_name: str
    commodity_id: int
    commodity_name: str
    commodity_kannada_name: str | None = None
    commodity_hindi_name: str | None = None
    category: str = "other"
    forecast_date: date
    horizon_days: int
    predicted_price_per_kg: Num
    lower_bound: Num | None
    upper_bound: Num | None
    model_version: str
    metrics: dict | None
    generated_at: datetime


class ForecastResponse(BaseModel):
    items: list[ForecastOut]
    note: str
