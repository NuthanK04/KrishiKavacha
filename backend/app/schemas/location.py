from __future__ import annotations

from app.schemas.common import Num, ORMModel


class StateOut(ORMModel):
    id: int
    name: str
    code: str | None


class DistrictOut(ORMModel):
    id: int
    state_id: int
    name: str


class MarketOut(ORMModel):
    id: int
    name: str
    district_id: int
    district_name: str
    state_id: int
    state_name: str
    external_market_id: str | None
    latitude: Num | None
    longitude: Num | None
    is_active: bool


class CommodityOut(ORMModel):
    id: int
    name: str
    kannada_name: str | None
    hindi_name: str | None
    category: str
    is_active: bool


class CommodityDetail(CommodityOut):
    aliases: list[str]
