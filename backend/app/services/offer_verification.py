"""Trader offer verification and net earnings calculation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import NotFoundError
from app.models import Commodity, Market, MarketPrice, TraderOfferCheck
from app.schemas.intelligence import (
    HistoricalRange,
    NetEarningsRequest,
    NetEarningsResponse,
    OfferCheckRequest,
    OfferCheckResponse,
    ReferencePrice,
    SellingCosts,
)
from app.services.anomaly_detection import assess_offer
from app.utils.date_utils import today_in

TWO = Decimal("0.01")
FOUR = Decimal("0.0001")
REFERENCE_MAX_AGE_DAYS = 14

OFFER_DISCLAIMER = (
    "The reported modal price is a market reference, not a guaranteed selling price. "
    "Differences can be explained by variety, quality, grade, quantity, transport, "
    "commission and market fees. KrishiKavach does not judge any trader."
)


def m(value: Decimal) -> Decimal:
    return value.quantize(TWO, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class CostBreakdown:
    transportation: Decimal
    commission: Decimal
    market_fees: Decimal
    other: Decimal

    @property
    def total(self) -> Decimal:
        return self.transportation + self.commission + self.market_fees + self.other


def selling_costs(costs: SellingCosts, gross: Decimal) -> CostBreakdown:
    commission = costs.commission_amount + gross * costs.commission_percent / 100
    return CostBreakdown(
        m(costs.transportation_cost), m(commission), m(costs.market_fees), m(costs.other_costs)
    )


def net_earnings(request: NetEarningsRequest) -> NetEarningsResponse:
    gross = m(request.quantity_kg * request.price_per_kg)
    costs = selling_costs(request, gross)
    net = m(gross - costs.total)
    return NetEarningsResponse(
        gross_revenue=gross,
        commission=costs.commission,
        total_costs=costs.total,
        net_earnings=net,
        net_per_kg=(net / request.quantity_kg).quantize(FOUR),
        breakdown={
            "transportation": costs.transportation,
            "commission": costs.commission,
            "market_fees": costs.market_fees,
            "other": costs.other,
        },
    )


def find_reference(
    session: Session,
    *,
    market_id: int,
    commodity_id: int,
    variety: str | None,
    grade: str | None,
    on_or_before,
    include_demo: bool = True,
) -> tuple[MarketPrice | None, list[str]]:
    """Most specific recent price: variety+grade, then variety, then any."""
    oldest = on_or_before - timedelta(days=REFERENCE_MAX_AGE_DAYS)
    base = select(MarketPrice).where(
        MarketPrice.market_id == market_id,
        MarketPrice.commodity_id == commodity_id,
        MarketPrice.price_date.between(oldest, on_or_before),
    )
    if not include_demo:
        base = base.where(MarketPrice.is_demo.is_(False))
    order = (
        MarketPrice.is_demo.asc(),
        MarketPrice.price_date.desc(),
        MarketPrice.modal_price_per_kg.desc(),
    )
    attempts: list[tuple[list[str], list]] = []
    if variety and grade:
        attempts.append(
            (
                ["variety", "grade"],
                [
                    func.lower(MarketPrice.variety) == variety.lower(),
                    func.lower(MarketPrice.grade) == grade.lower(),
                ],
            )
        )
    if variety:
        attempts.append((["variety"], [func.lower(MarketPrice.variety) == variety.lower()]))
    attempts.append(([], []))
    for matched, conditions in attempts:
        row = session.scalar(base.where(*conditions).order_by(*order).limit(1))
        if row is not None:
            return row, matched
    return None, []


def historical_range(
    session: Session, *, market_id: int, commodity_id: int, end, days: int = 30
) -> HistoricalRange:
    start = end - timedelta(days=days)
    low, high, avg, count = session.execute(
        select(
            func.min(MarketPrice.modal_price_per_kg),
            func.max(MarketPrice.modal_price_per_kg),
            func.avg(MarketPrice.modal_price_per_kg),
            func.count(),
        ).where(
            MarketPrice.market_id == market_id,
            MarketPrice.commodity_id == commodity_id,
            MarketPrice.price_date.between(start, end),
        )
    ).one()
    return HistoricalRange(
        days=days,
        observations=count,
        lowest_modal_per_kg=low,
        highest_modal_per_kg=high,
        average_modal_per_kg=Decimal(avg).quantize(FOUR) if avg is not None else None,
    )


def verify_offer(
    session: Session, settings: Settings, request: OfferCheckRequest, *, farmer_id: int | None
) -> OfferCheckResponse:
    market = session.get(Market, request.market_id)
    commodity = session.get(Commodity, request.commodity_id)
    if market is None:
        raise NotFoundError("Market not found")
    if commodity is None:
        raise NotFoundError("Commodity not found")

    today = today_in(settings.timezone)
    ref, matched = find_reference(
        session,
        market_id=market.id,
        commodity_id=commodity.id,
        variety=request.variety,
        grade=request.grade,
        on_or_before=today,
    )
    hist = historical_range(session, market_id=market.id, commodity_id=commodity.id, end=today)

    qty = request.quantity_kg
    offer = request.offered_price_per_kg
    gross_offer = m(qty * offer)
    reference_out = None
    gross_ref = diff_kg = pct = gross_diff = net_market = net_diff = additional = None
    costs = selling_costs(request, gross_offer)

    if ref is not None:
        age = (today - ref.price_date).days
        ref_price = ref.modal_price_per_kg
        reference_out = ReferencePrice(
            market_price_id=ref.id,
            market_name=market.name,
            variety=ref.variety,
            grade=ref.grade,
            modal_price_per_kg=ref_price,
            minimum_price_per_kg=ref.minimum_price_per_kg,
            maximum_price_per_kg=ref.maximum_price_per_kg,
            price_date=ref.price_date,
            age_days=age,
            is_stale=age >= settings.price_stale_after_days,
            source=ref.source,
            is_demo=ref.is_demo,
            matched_on=matched,
        )
        gross_ref = m(qty * ref_price)
        # Costs are what the farmer would pay to sell at the market themselves.
        costs = selling_costs(request, gross_ref)
        diff_kg = (ref_price - offer).quantize(FOUR)
        pct = (diff_kg / ref_price * 100).quantize(TWO) if ref_price else None
        gross_diff = m(gross_ref - gross_offer)
        net_market = m(gross_ref - costs.total)
        net_diff = m(net_market - gross_offer)
        additional = max(net_diff, Decimal("0.00"))

    assessment = assess_offer(
        offer=offer,
        reference=ref.modal_price_per_kg if ref else None,
        reference_min=ref.minimum_price_per_kg if ref else None,
        historical_low=hist.lowest_modal_per_kg,
        costs_per_kg=(costs.total / qty) if qty else Decimal("0"),
        reference_is_stale=reference_out.is_stale if reference_out else True,
        variety_matched=not request.variety or "variety" in matched,
    )
    reasons = list(assessment.reasons)
    if reference_out and reference_out.is_demo:
        reasons.insert(0, "The reference is DEMONSTRATION data, not an official price.")

    check_id = None
    if request.save:
        check = TraderOfferCheck(
            farmer_id=farmer_id,
            market_price_id=ref.id if ref else None,
            commodity_id=commodity.id,
            market_id=market.id,
            variety=request.variety,
            grade=request.grade,
            quantity=qty,
            offered_price=offer,
            reference_price=ref.modal_price_per_kg if ref else None,
            transportation_cost=costs.transportation,
            commission=costs.commission,
            other_costs=costs.other + costs.market_fees,
            percentage_difference=pct,
            estimated_net_difference=net_diff,
            assessment=assessment.level,
        )
        session.add(check)
        session.flush()
        check_id = check.id

    return OfferCheckResponse(
        check_id=check_id,
        assessment=assessment.level,
        reference=reference_out,
        historical_range=hist,
        quantity_kg=qty,
        offered_price_per_kg=offer,
        price_difference_per_kg=diff_kg,
        percentage_below_reference=pct,
        gross_revenue_at_offer=gross_offer,
        gross_revenue_at_reference=gross_ref,
        gross_revenue_difference=gross_diff,
        total_selling_costs=costs.total,
        estimated_net_at_market=net_market,
        estimated_net_difference=net_diff,
        potential_additional_earnings=additional,
        reasons=reasons,
        disclaimer=OFFER_DISCLAIMER,
    )
