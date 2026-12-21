"""Best market recommendation by estimated net earnings, not by price alone."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import NotFoundError
from app.models import Commodity, District, Market, MarketPrice
from app.schemas.intelligence import (
    BestMarketRequest,
    BestMarketResponse,
    CandidateMarket,
    MarketOption,
)
from app.services.offer_verification import find_reference, m, selling_costs
from app.utils.date_utils import today_in

DISCLAIMER = (
    "Estimates use reported modal prices and the costs you entered. Distances and transport "
    "costs are not estimated automatically. Actual prices depend on quality and grade."
)


def inr(value: Decimal) -> str:
    """Indian digit grouping, e.g. 123456.5 -> 'Rs.1,23,457'."""
    whole = str(int(value.quantize(Decimal("1"))))
    sign, digits = ("-", whole[1:]) if whole.startswith("-") else ("", whole)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        head = ",".join([head[max(i - 2, 0) : i] for i in range(len(head), 0, -2)][::-1])
        digits = f"{head},{tail}"
    return f"Rs.{sign}{digits}"


def recommend(
    session: Session, settings: Settings, request: BestMarketRequest
) -> BestMarketResponse:
    commodity = session.get(Commodity, request.commodity_id)
    if commodity is None:
        raise NotFoundError("Commodity not found")
    today = today_in(settings.timezone)
    oldest = today - timedelta(days=request.max_price_age_days)

    candidates = list(request.candidates)
    if not candidates:
        stmt = (
            select(MarketPrice.market_id)
            .distinct()
            .join(Market, Market.id == MarketPrice.market_id)
            .join(District, District.id == Market.district_id)
            .where(MarketPrice.commodity_id == commodity.id, MarketPrice.price_date >= oldest)
        )
        if request.state_id:
            stmt = stmt.where(District.state_id == request.state_id)
        candidates = [CandidateMarket(market_id=mid) for mid in session.scalars(stmt).all()[:30]]

    options: list[MarketOption] = []
    unavailable: list[int] = []
    for cand in candidates:
        market = session.get(Market, cand.market_id)
        if market is None:
            unavailable.append(cand.market_id)
            continue
        ref, _ = find_reference(
            session,
            market_id=market.id,
            commodity_id=commodity.id,
            variety=request.variety,
            grade=None,
            on_or_before=today,
        )
        if ref is None or ref.price_date < oldest:
            unavailable.append(market.id)
            continue
        gross = m(request.quantity_kg * ref.modal_price_per_kg)
        costs = selling_costs(cand, gross)
        net = m(gross - costs.total)
        age = (today - ref.price_date).days
        provided = costs.total > 0
        parts = [f"Rs.{ref.modal_price_per_kg.normalize():f}/kg on {ref.price_date:%d-%m-%Y}"]
        if provided:
            parts.append(f"minus {inr(costs.total)} costs")
        else:
            parts.append("no costs entered, so net equals gross")
        if age >= settings.price_stale_after_days:
            parts.append(f"price is {age} days old")
        if ref.is_demo:
            parts.append("DEMONSTRATION data")
        options.append(
            MarketOption(
                rank=0,
                market_id=market.id,
                market_name=market.name,
                district_name=market.district.name,
                variety=ref.variety,
                reported_price_per_kg=ref.modal_price_per_kg,
                price_date=ref.price_date,
                age_days=age,
                is_stale=age >= settings.price_stale_after_days,
                is_demo=ref.is_demo,
                distance_km=None,
                gross_revenue=gross,
                transportation_cost=costs.transportation,
                commission=costs.commission,
                market_fees=costs.market_fees,
                other_costs=costs.other,
                estimated_net_earnings=net,
                costs_provided=provided,
                explanation="; ".join(parts),
            )
        )

    options.sort(key=lambda o: (o.estimated_net_earnings, -o.age_days), reverse=True)
    for i, option in enumerate(options, start=1):
        option.rank = i

    if not options:
        recommendation = "No market has a recent reported price for this commodity."
    else:
        best = options[0]
        recommendation = (
            f"{best.market_name} gives the highest estimated net earnings: "
            f"{inr(best.estimated_net_earnings)}."
        )
        if len(options) > 1:
            gap = best.estimated_net_earnings - options[1].estimated_net_earnings
            recommendation += f" That is {inr(gap)} more than {options[1].market_name}."
        if not best.costs_provided:
            recommendation += " Enter transport and commission costs for a fairer comparison."
    return BestMarketResponse(
        commodity_id=commodity.id,
        commodity_name=commodity.name,
        quantity_kg=request.quantity_kg.quantize(Decimal("0.01")),
        options=options,
        unavailable_market_ids=unavailable,
        recommendation=recommendation,
        disclaimer=DISCLAIMER,
    )
