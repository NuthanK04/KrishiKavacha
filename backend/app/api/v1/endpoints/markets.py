"""States, districts and APMC markets."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import exists, func, select
from sqlalchemy.orm import joinedload

from app.core.dependencies import DbDep
from app.core.exceptions import NotFoundError
from app.models import District, Market, MarketPrice, State
from app.schemas.location import DistrictOut, MarketOut, StateOut

router = APIRouter(tags=["locations"])


def market_out(market: Market) -> MarketOut:
    return MarketOut(
        id=market.id,
        name=market.name,
        district_id=market.district_id,
        district_name=market.district.name,
        state_id=market.district.state_id,
        state_name=market.district.state.name,
        external_market_id=market.external_market_id,
        latitude=market.latitude,
        longitude=market.longitude,
        is_active=market.is_active,
    )


@router.get("/states", response_model=list[StateOut])
def list_states(db: DbDep) -> list[State]:
    return list(db.scalars(select(State).order_by(State.name)))


@router.get("/districts", response_model=list[DistrictOut])
def list_districts(db: DbDep, state_id: int | None = None) -> list[District]:
    stmt = select(District).order_by(District.name)
    if state_id:
        stmt = stmt.where(District.state_id == state_id)
    return list(db.scalars(stmt))


@router.get("/markets", response_model=list[MarketOut])
def list_markets(
    db: DbDep,
    state_id: int | None = None,
    district_id: int | None = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
    with_prices: bool = False,
    commodity_id: int | None = None,
) -> list[MarketOut]:
    stmt = (
        select(Market)
        .join(District)
        .where(Market.is_active.is_(True))
        .options(joinedload(Market.district).joinedload(District.state))
        .order_by(Market.name)
    )
    if state_id:
        stmt = stmt.where(District.state_id == state_id)
    if district_id:
        stmt = stmt.where(Market.district_id == district_id)
    if q:
        term = f"%{q.lower()}%"
        stmt = stmt.where(func.lower(Market.name).like(term) | func.lower(District.name).like(term))
    if with_prices or commodity_id:
        cond = MarketPrice.market_id == Market.id
        if commodity_id:
            cond = cond & (MarketPrice.commodity_id == commodity_id)
        stmt = stmt.where(exists().where(cond))
    return [market_out(m) for m in db.scalars(stmt).unique()]


@router.get("/markets/{market_id}", response_model=MarketOut)
def get_market(market_id: int, db: DbDep) -> MarketOut:
    market = db.get(Market, market_id)
    if market is None:
        raise NotFoundError("Market not found")
    return market_out(market)
