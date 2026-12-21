from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.core.dependencies import DbDep, SettingsDep
from app.schemas.price import PriceHistory, PricePage, PriceSummary, PriceTrend
from app.services import price_service
from app.services.price_service import PriceFilters
from app.utils.pagination import PageDep

router = APIRouter(prefix="/prices", tags=["prices"])

Sort = Literal["commodity", "market", "price_desc", "price_asc", "date_desc"]


@router.get("/latest", response_model=PricePage)
def latest(
    db: DbDep,
    settings: SettingsDep,
    page: PageDep,
    state_id: int | None = None,
    district_id: int | None = None,
    market_id: int | None = None,
    commodity_id: int | None = None,
    category: str | None = None,
    variety: Annotated[str | None, Query(max_length=120)] = None,
    grade: Annotated[str | None, Query(max_length=60)] = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    include_demo: bool = True,
    sort: Sort = "commodity",
) -> PricePage:
    filters = PriceFilters(
        state_id=state_id,
        district_id=district_id,
        market_id=market_id,
        commodity_id=commodity_id,
        category=category,
        variety=variety,
        grade=grade,
        q=q,
        date_from=date_from,
        date_to=date_to,
        include_demo=include_demo,
    )
    return price_service.latest_prices(
        db, settings, filters, page=page.page, page_size=page.page_size, sort=sort
    )


@router.get("/history", response_model=PriceHistory)
def history(
    db: DbDep,
    settings: SettingsDep,
    market_id: int,
    commodity_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
    variety: Annotated[str | None, Query(max_length=120)] = None,
    include_demo: bool = True,
) -> PriceHistory:
    return price_service.price_history(
        db,
        settings,
        market_id=market_id,
        commodity_id=commodity_id,
        start=start_date,
        end=end_date,
        variety=variety,
        include_demo=include_demo,
    )


@router.get("/compare", response_model=PricePage)
def compare(
    db: DbDep,
    settings: SettingsDep,
    commodity_id: int,
    market_ids: Annotated[list[int] | None, Query(max_length=30)] = None,
    state_id: int | None = None,
    district_id: int | None = None,
    variety: Annotated[str | None, Query(max_length=120)] = None,
    include_demo: bool = True,
) -> PricePage:
    return price_service.compare_markets(
        db,
        settings,
        commodity_id=commodity_id,
        market_ids=market_ids,
        state_id=state_id,
        district_id=district_id,
        variety=variety,
        include_demo=include_demo,
    )


@router.get("/trends", response_model=PriceTrend)
def trends(
    db: DbDep,
    settings: SettingsDep,
    market_id: int,
    commodity_id: int,
    days: Annotated[int, Query(ge=7, le=730)] = 30,
    variety: Annotated[str | None, Query(max_length=120)] = None,
    include_demo: bool = True,
) -> PriceTrend:
    return price_service.price_trend(
        db,
        settings,
        market_id=market_id,
        commodity_id=commodity_id,
        days=days,
        variety=variety,
        include_demo=include_demo,
    )


@router.get("/summary", response_model=PriceSummary)
def summary(db: DbDep, settings: SettingsDep) -> PriceSummary:
    return price_service.summary(db, settings)
