from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import exists, func, or_, select

from app.core.dependencies import DbDep
from app.core.exceptions import NotFoundError
from app.models import Commodity, CommodityAlias, MarketPrice
from app.schemas.location import CommodityDetail, CommodityOut

router = APIRouter(prefix="/commodities", tags=["commodities"])


@router.get("", response_model=list[CommodityOut])
def list_commodities(
    db: DbDep,
    category: str | None = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
    with_prices: bool = False,
    include_inactive: bool = False,
) -> list[Commodity]:
    stmt = select(Commodity).order_by(Commodity.name)
    if not include_inactive:
        stmt = stmt.where(Commodity.is_active.is_(True))
    if category:
        stmt = stmt.where(Commodity.category == category)
    if q:
        term = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Commodity.name).like(term),
                Commodity.id.in_(
                    select(CommodityAlias.commodity_id).where(CommodityAlias.alias.like(term))
                ),
            )
        )
    if with_prices:
        stmt = stmt.where(exists().where(MarketPrice.commodity_id == Commodity.id))
    return list(db.scalars(stmt))


@router.get("/{commodity_id}", response_model=CommodityDetail)
def get_commodity(commodity_id: int, db: DbDep) -> CommodityDetail:
    commodity = db.get(Commodity, commodity_id)
    if commodity is None:
        raise NotFoundError("Commodity not found")
    return CommodityDetail(
        **CommodityOut.model_validate(commodity).model_dump(),
        aliases=sorted(a.alias for a in commodity.aliases),
    )
