"""Read side of market prices: latest, history, comparison, trends, summary."""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import NotFoundError
from app.models import Commodity, CommodityAlias, District, IngestionLog, Market, MarketPrice, State
from app.schemas.price import (
    Freshness,
    HistoryPoint,
    HistorySeries,
    MonthlyAverage,
    PriceHistory,
    PriceOut,
    PricePage,
    PriceSummary,
    PriceTrend,
    TrendPoint,
)
from app.utils.date_utils import freshness, today_in

DISCLAIMER = (
    "Prices are reported wholesale market references (AGMARKNET via data.gov.in), not "
    "guaranteed selling prices. Actual prices depend on variety, quality, grade and quantity."
)
FLAT_THRESHOLD = Decimal("2")


def _pct(new: Decimal, old: Decimal) -> Decimal | None:
    if old == 0:
        return None
    return ((new - old) / old * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass
class PriceFilters:
    state_id: int | None = None
    district_id: int | None = None
    market_id: int | None = None
    market_ids: list[int] | None = None
    commodity_id: int | None = None
    category: str | None = None
    variety: str | None = None
    grade: str | None = None
    q: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    include_demo: bool = True


def _apply_filters(stmt: Select, f: PriceFilters) -> Select:
    conditions = []
    if f.market_id:
        conditions.append(MarketPrice.market_id == f.market_id)
    if f.market_ids:
        conditions.append(MarketPrice.market_id.in_(f.market_ids))
    if f.commodity_id:
        conditions.append(MarketPrice.commodity_id == f.commodity_id)
    if f.district_id:
        conditions.append(Market.district_id == f.district_id)
    if f.state_id:
        conditions.append(District.state_id == f.state_id)
    if f.category:
        conditions.append(Commodity.category == f.category)
    if f.variety:
        conditions.append(func.lower(MarketPrice.variety) == f.variety.lower())
    if f.grade:
        conditions.append(func.lower(MarketPrice.grade) == f.grade.lower())
    if f.date_from:
        conditions.append(MarketPrice.price_date >= f.date_from)
    if f.date_to:
        conditions.append(MarketPrice.price_date <= f.date_to)
    if not f.include_demo:
        conditions.append(MarketPrice.is_demo.is_(False))
    if f.q:
        term = f"%{f.q.strip().lower()}%"
        alias_match = select(CommodityAlias.commodity_id).where(CommodityAlias.alias.like(term))
        conditions.append(
            or_(
                func.lower(Commodity.name).like(term),
                Commodity.id.in_(alias_match),
                func.lower(Market.name).like(term),
                func.lower(District.name).like(term),
            )
        )
    return stmt.where(and_(*conditions)) if conditions else stmt


def _joined(stmt: Select) -> Select:
    return (
        stmt.join(Market, Market.id == MarketPrice.market_id)
        .join(District, District.id == Market.district_id)
        .join(State, State.id == District.state_id)
        .join(Commodity, Commodity.id == MarketPrice.commodity_id)
    )


def latest_prices(
    session: Session,
    settings: Settings,
    f: PriceFilters,
    *,
    page: int = 1,
    page_size: int = 50,
    sort: str = "commodity",
) -> PricePage:
    partition = (
        MarketPrice.market_id,
        MarketPrice.commodity_id,
        MarketPrice.variety,
        MarketPrice.grade,
    )
    order = (MarketPrice.is_demo.asc(), MarketPrice.price_date.desc())
    rn = func.row_number().over(partition_by=partition, order_by=order).label("rn")
    prev_modal = (
        func.lead(MarketPrice.modal_price_per_kg)
        .over(partition_by=partition, order_by=order)
        .label("prev_modal")
    )
    prev_date = (
        func.lead(MarketPrice.price_date)
        .over(partition_by=partition, order_by=order)
        .label("prev_date")
    )

    inner = _apply_filters(
        _joined(
            select(
                MarketPrice.id,
                MarketPrice.market_id,
                Market.name.label("market_name"),
                District.name.label("district_name"),
                State.name.label("state_name"),
                MarketPrice.commodity_id,
                Commodity.name.label("commodity_name"),
                Commodity.kannada_name,
                Commodity.hindi_name,
                Commodity.category,
                MarketPrice.variety,
                MarketPrice.grade,
                MarketPrice.minimum_price,
                MarketPrice.maximum_price,
                MarketPrice.modal_price,
                MarketPrice.original_unit,
                MarketPrice.normalized_unit,
                MarketPrice.minimum_price_per_kg,
                MarketPrice.maximum_price_per_kg,
                MarketPrice.modal_price_per_kg,
                MarketPrice.price_date,
                MarketPrice.source,
                MarketPrice.retrieved_at,
                MarketPrice.is_demo,
                rn,
                prev_modal,
                prev_date,
            )
        ),
        f,
    ).subquery()
    base = select(inner).where(inner.c.rn == 1)
    total = session.scalar(select(func.count()).select_from(base.subquery())) or 0
    sort_col = {
        "price_desc": inner.c.modal_price_per_kg.desc(),
        "price_asc": inner.c.modal_price_per_kg.asc(),
        "date_desc": inner.c.price_date.desc(),
        "market": inner.c.market_name.asc(),
    }.get(sort, inner.c.commodity_name.asc())
    rows = (
        session.execute(
            base.order_by(sort_col, inner.c.market_name, inner.c.variety)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .mappings()
        .all()
    )

    today = today_in(settings.timezone)
    items = []
    for r in rows:
        fr = freshness(r["price_date"], today, settings.price_stale_after_days)
        change = _pct(r["modal_price_per_kg"], r["prev_modal"]) if r["prev_modal"] else None
        trend = (
            "unknown"
            if change is None
            else ("flat" if abs(change) < FLAT_THRESHOLD else ("up" if change > 0 else "down"))
        )
        items.append(
            PriceOut(
                id=r["id"],
                market_id=r["market_id"],
                market_name=r["market_name"],
                district_name=r["district_name"],
                state_name=r["state_name"],
                commodity_id=r["commodity_id"],
                commodity_name=r["commodity_name"],
                commodity_kannada_name=r["kannada_name"],
                commodity_hindi_name=r["hindi_name"],
                category=r["category"],
                variety=r["variety"],
                grade=r["grade"],
                minimum_price=r["minimum_price"],
                maximum_price=r["maximum_price"],
                modal_price=r["modal_price"],
                original_unit=r["original_unit"],
                normalized_unit=r["normalized_unit"],
                minimum_price_per_kg=r["minimum_price_per_kg"],
                maximum_price_per_kg=r["maximum_price_per_kg"],
                modal_price_per_kg=r["modal_price_per_kg"],
                price_date=r["price_date"],
                source=r["source"],
                retrieved_at=r["retrieved_at"],
                is_demo=r["is_demo"],
                freshness=Freshness(
                    age_days=fr.age_days, is_today=fr.is_today, is_stale=fr.is_stale, label=fr.label
                ),
                previous_modal_price_per_kg=r["prev_modal"],
                previous_price_date=r["prev_date"],
                change_percent=change,
                trend=trend,
            )
        )
    data_as_of = max((i.price_date for i in items), default=None)
    return PricePage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        data_as_of=data_as_of,
        disclaimer=DISCLAIMER,
    )


def _get_market(session: Session, market_id: int) -> Market:
    market = session.get(Market, market_id)
    if market is None:
        raise NotFoundError("Market not found")
    return market


def _get_commodity(session: Session, commodity_id: int) -> Commodity:
    commodity = session.get(Commodity, commodity_id)
    if commodity is None:
        raise NotFoundError("Commodity not found")
    return commodity


def price_history(
    session: Session,
    settings: Settings,
    *,
    market_id: int,
    commodity_id: int,
    start: date | None,
    end: date | None,
    variety: str | None,
    include_demo: bool = True,
) -> PriceHistory:
    market = _get_market(session, market_id)
    commodity = _get_commodity(session, commodity_id)
    end = end or today_in(settings.timezone)
    start = start or end - timedelta(days=30)
    stmt = select(MarketPrice).where(
        MarketPrice.market_id == market_id,
        MarketPrice.commodity_id == commodity_id,
        MarketPrice.price_date.between(start, end),
    )
    if variety:
        stmt = stmt.where(func.lower(MarketPrice.variety) == variety.lower())
    if not include_demo:
        stmt = stmt.where(MarketPrice.is_demo.is_(False))
    rows = session.scalars(stmt.order_by(MarketPrice.price_date)).all()
    grouped: dict[tuple[str, str], list[HistoryPoint]] = {}
    for row in rows:
        grouped.setdefault((row.variety, row.grade), []).append(
            HistoryPoint(
                price_date=row.price_date,
                minimum_price_per_kg=row.minimum_price_per_kg,
                maximum_price_per_kg=row.maximum_price_per_kg,
                modal_price_per_kg=row.modal_price_per_kg,
                source=row.source,
                is_demo=row.is_demo,
            )
        )
    series = sorted(
        (HistorySeries(variety=v, grade=g, points=p) for (v, g), p in grouped.items()),
        key=lambda s: -len(s.points),
    )
    return PriceHistory(
        market_id=market.id,
        market_name=market.name,
        commodity_id=commodity.id,
        commodity_name=commodity.name,
        start_date=start,
        end_date=end,
        series=series,
        note="Only reported dates are included; days without a report are not filled in.",
    )


def compare_markets(
    session: Session,
    settings: Settings,
    *,
    commodity_id: int,
    market_ids: list[int] | None,
    state_id: int | None,
    district_id: int | None,
    variety: str | None,
    include_demo: bool = True,
) -> PricePage:
    _get_commodity(session, commodity_id)
    f = PriceFilters(
        commodity_id=commodity_id,
        market_ids=market_ids or None,
        state_id=state_id,
        district_id=district_id,
        variety=variety,
        include_demo=include_demo,
    )
    return latest_prices(session, settings, f, page=1, page_size=200, sort="price_desc")


def price_trend(
    session: Session,
    settings: Settings,
    *,
    market_id: int,
    commodity_id: int,
    days: int,
    variety: str | None,
    include_demo: bool = True,
) -> PriceTrend:
    _get_market(session, market_id)
    _get_commodity(session, commodity_id)
    end = today_in(settings.timezone)
    start = end - timedelta(days=days - 1)

    def daily(stmt: Select) -> Select:
        stmt = stmt.where(
            MarketPrice.market_id == market_id, MarketPrice.commodity_id == commodity_id
        )
        if variety:
            stmt = stmt.where(func.lower(MarketPrice.variety) == variety.lower())
        if not include_demo:
            stmt = stmt.where(MarketPrice.is_demo.is_(False))
        return stmt

    rows = session.execute(
        daily(select(MarketPrice.price_date, func.avg(MarketPrice.modal_price_per_kg)))
        .where(MarketPrice.price_date.between(start, end))
        .group_by(MarketPrice.price_date)
        .order_by(MarketPrice.price_date)
    ).all()
    q = Decimal("0.0001")
    points = [TrendPoint(price_date=d, modal_price_per_kg=Decimal(v).quantize(q)) for d, v in rows]
    values = [p.modal_price_per_kg for p in points]

    monthly = session.execute(
        daily(
            select(
                func.extract("month", MarketPrice.price_date).label("m"),
                func.avg(MarketPrice.modal_price_per_kg),
                func.count(),
            )
        )
        .group_by("m")
        .order_by("m")
    ).all()

    volatility = None
    if len(values) >= 3:
        changes = [float((b - a) / a * 100) for a, b in zip(values, values[1:], strict=False) if a]
        if len(changes) >= 2:
            volatility = Decimal(str(statistics.stdev(changes))).quantize(Decimal("0.01"))
    sufficient = len(values) >= max(3, days // 7)
    return PriceTrend(
        market_id=market_id,
        commodity_id=commodity_id,
        period_days=days,
        start_date=start,
        end_date=end,
        observations=len(values),
        missing_days=days - len(values),
        first_price=values[0] if values else None,
        last_price=values[-1] if values else None,
        change_percent=_pct(values[-1], values[0]) if len(values) >= 2 else None,
        minimum=min(values) if values else None,
        maximum=max(values) if values else None,
        average=(sum(values) / len(values)).quantize(q) if values else None,
        volatility_percent=volatility,
        points=points,
        seasonal_monthly=[
            MonthlyAverage(
                month=int(m), average_modal_price_per_kg=Decimal(a).quantize(q), observations=c
            )
            for m, a, c in monthly
        ],
        sufficient_data=sufficient,
        note="Change and volatility use reported days only. Volatility is the standard "
        "deviation of day-to-day % changes."
        + ("" if sufficient else " Not enough observations for a reliable trend."),
    )


def summary(session: Session, settings: Settings) -> PriceSummary:
    latest = session.scalar(
        select(func.max(MarketPrice.price_date)).where(MarketPrice.is_demo.is_(False))
    )
    latest_any = latest or session.scalar(select(func.max(MarketPrice.price_date)))
    window = (latest_any or date.min) - timedelta(days=7)
    markets = (
        session.scalar(
            select(func.count(func.distinct(MarketPrice.market_id))).where(
                MarketPrice.price_date >= window
            )
        )
        or 0
    )
    commodities = (
        session.scalar(
            select(func.count(func.distinct(MarketPrice.commodity_id))).where(
                MarketPrice.price_date >= window
            )
        )
        or 0
    )
    total = session.scalar(select(func.count()).select_from(MarketPrice)) or 0
    demo = (
        session.scalar(
            select(func.count()).select_from(MarketPrice).where(MarketPrice.is_demo.is_(True))
        )
        or 0
    )
    last_log = session.scalar(
        select(IngestionLog)
        .where(IngestionLog.trigger != "csv")
        .order_by(IngestionLog.started_at.desc())
        .limit(1)
    )
    today = today_in(settings.timezone)
    return PriceSummary(
        latest_price_date=latest_any,
        markets_with_data=markets,
        commodities_with_data=commodities,
        price_records=total,
        official_records=total - demo,
        demo_records=demo,
        last_ingestion_at=last_log.completed_at if last_log else None,
        last_ingestion_status=last_log.status if last_log else None,
        is_stale=latest is None or (today - latest).days >= settings.price_stale_after_days,
        stale_after_days=settings.price_stale_after_days,
    )
