"""Lookups and get-or-create for states, districts, markets and commodities."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.seed import normalize_alias
from app.models import Commodity, CommodityAlias, District, Market, State
from app.models.enums import CommodityCategory


class ReferenceCache:
    """Per-run cache so ingesting thousands of rows doesn't query per row."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self._states: dict[str, State] = {}
        self._districts: dict[tuple[int, str], District] = {}
        self._markets: dict[tuple[int, str], Market] = {}
        self._commodities: dict[str, Commodity] | None = None

    def state(self, name: str) -> State:
        key = name.lower()
        if key not in self._states:
            state = self.session.scalar(select(State).where(func.lower(State.name) == key))
            if state is None:
                state = State(name=name)
                self.session.add(state)
                self.session.flush()
            self._states[key] = state
        return self._states[key]

    def district(self, state: State, name: str) -> District:
        key = (state.id, name.lower())
        if key not in self._districts:
            district = self.session.scalar(
                select(District).where(
                    District.state_id == state.id, func.lower(District.name) == key[1]
                )
            )
            if district is None:
                district = District(state_id=state.id, name=name)
                self.session.add(district)
                self.session.flush()
            self._districts[key] = district
        return self._districts[key]

    def market(self, district: District, name: str) -> Market:
        key = (district.id, name.lower())
        if key not in self._markets:
            market = self.session.scalar(
                select(Market).where(
                    Market.district_id == district.id, func.lower(Market.name) == key[1]
                )
            )
            if market is None:
                market = Market(district_id=district.id, name=name)
                self.session.add(market)
                self.session.flush()
            self._markets[key] = market
        return self._markets[key]

    def _load_commodities(self) -> dict[str, Commodity]:
        if self._commodities is None:
            rows = self.session.execute(
                select(CommodityAlias.alias, Commodity).join(Commodity)
            ).all()
            self._commodities = {alias: commodity for alias, commodity in rows}
            for commodity in self.session.scalars(select(Commodity)):
                self._commodities.setdefault(normalize_alias(commodity.name), commodity)
        return self._commodities

    def commodity(self, name: str) -> Commodity:
        """Resolve a source commodity name; unknown commodities are added (extensible list)."""
        known = self._load_commodities()
        key = normalize_alias(name)
        if key not in known:
            commodity = Commodity(name=name, category=CommodityCategory.OTHER)
            self.session.add(commodity)
            self.session.flush()
            self.session.add(CommodityAlias(commodity_id=commodity.id, alias=key, language="en"))
            self.session.flush()
            known[key] = commodity
        return known[key]


def resolve_commodity(session: Session, text: str) -> Commodity | None:
    key = normalize_alias(text)
    commodity = session.scalar(
        select(Commodity).join(CommodityAlias).where(CommodityAlias.alias == key)
    )
    if commodity is None:
        commodity = session.scalar(select(Commodity).where(func.lower(Commodity.name) == key))
    return commodity


def resolve_market(session: Session, text: str) -> Market | None:
    """Match a market by exact name, '<name> apmc', prefix, then district."""
    key = normalize_alias(text)
    if not key:
        return None
    for candidate_name in (key, f"{key} apmc", f"apmc {key}"):
        market = session.scalar(
            select(Market).where(
                func.lower(Market.name) == candidate_name, Market.is_active.is_(True)
            )
        )
        if market:
            return market
    candidates = session.scalars(
        select(Market)
        .where(func.lower(Market.name).startswith(key), Market.is_active.is_(True))
        .order_by(func.length(Market.name))
        .limit(1)
    ).all()
    if candidates:
        return candidates[0]
    # District name match (e.g. "bengaluru" when the market is "Bangalore").
    return session.scalar(
        select(Market)
        .join(District)
        .where(func.lower(District.name) == key, Market.is_active.is_(True))
        .order_by(Market.name)
        .limit(1)
    )
