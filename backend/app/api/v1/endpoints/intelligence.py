from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request
from sqlalchemy import select

from app.core.dependencies import DbDep, OptionalUserDep, SettingsDep, client_ip
from app.core.rate_limit import limiter
from app.models import Commodity, Market, PriceForecast
from app.schemas.intelligence import (
    AnomalyResponse,
    BestMarketRequest,
    BestMarketResponse,
    ForecastOut,
    ForecastResponse,
    NetEarningsRequest,
    NetEarningsResponse,
    OfferCheckRequest,
    OfferCheckResponse,
)
from app.services import analytics_service, market_recommendation, offer_verification
from app.utils.date_utils import today_in

router = APIRouter(prefix="/intelligence", tags=["market intelligence"])


@router.post("/verify-offer", response_model=OfferCheckResponse)
def verify_offer(
    body: OfferCheckRequest,
    request: Request,
    db: DbDep,
    settings: SettingsDep,
    user: OptionalUserDep,
) -> OfferCheckResponse:
    limiter.check(f"offer:{client_ip(request)}", limit=60, window_seconds=600)
    return offer_verification.verify_offer(db, settings, body, farmer_id=user.id if user else None)


@router.post("/best-market", response_model=BestMarketResponse)
def best_market(body: BestMarketRequest, db: DbDep, settings: SettingsDep) -> BestMarketResponse:
    return market_recommendation.recommend(db, settings, body)


@router.post("/net-earnings", response_model=NetEarningsResponse)
def net_earnings(body: NetEarningsRequest) -> NetEarningsResponse:
    return offer_verification.net_earnings(body)


@router.get("/anomalies", response_model=AnomalyResponse)
def anomalies(
    db: DbDep,
    settings: SettingsDep,
    days: Annotated[int, Query(ge=1, le=365)] = 30,
    min_checks: Annotated[int, Query(ge=1, le=100)] = 3,
    category: str | None = None,
    exclude_livestock: bool = True,
) -> AnomalyResponse:
    """Aggregated and anonymous. Groups with fewer than `min_checks` flagged checks are hidden."""
    return analytics_service.anomalies(
        db,
        settings,
        days=days,
        min_checks=min_checks,
        category=category,
        exclude_livestock=exclude_livestock,
    )


@router.get("/forecasts", response_model=ForecastResponse)
def forecasts(
    db: DbDep, settings: SettingsDep, market_id: int | None = None, commodity_id: int | None = None
) -> ForecastResponse:
    stmt = (
        select(
            PriceForecast,
            Market.name,
            Commodity.name,
            Commodity.kannada_name,
            Commodity.hindi_name,
            Commodity.category,
        )
        .join(Market, Market.id == PriceForecast.market_id)
        .join(Commodity, Commodity.id == PriceForecast.commodity_id)
        .where(PriceForecast.forecast_date >= today_in(settings.timezone))
        .order_by(PriceForecast.forecast_date)
        .limit(200)
    )
    if market_id:
        stmt = stmt.where(PriceForecast.market_id == market_id)
    if commodity_id:
        stmt = stmt.where(PriceForecast.commodity_id == commodity_id)
    items = [
        ForecastOut(
            market_id=f.market_id,
            market_name=mn,
            commodity_id=f.commodity_id,
            commodity_name=cn,
            commodity_kannada_name=kn,
            commodity_hindi_name=hi,
            category=cat,
            forecast_date=f.forecast_date,
            horizon_days=f.horizon_days,
            predicted_price_per_kg=f.predicted_price,
            lower_bound=f.lower_bound,
            upper_bound=f.upper_bound,
            model_version=f.model_version,
            metrics=f.metrics,
            generated_at=f.generated_at,
        )
        for f, mn, cn, kn, hi, cat in db.execute(stmt).all()
    ]
    return ForecastResponse(
        items=items,
        note="Forecasts are model estimates, not official prices. Generate them with the ml/ "
        "pipeline after enough history has been collected."
        if not items
        else "Forecasts are model estimates, not official prices.",
    )
