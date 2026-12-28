"""Aggregate analytics: anomaly summaries and the admin dashboard."""

from __future__ import annotations

import statistics
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.session import check_database
from app.models import (
    Commodity,
    IngestionLog,
    Market,
    MarketPrice,
    PriceReport,
    SmsLog,
    Subscription,
    TraderOfferCheck,
    User,
)
from app.models.enums import DeliveryStatus, ReviewStatus, SmsDirection, UserRole
from app.schemas.intelligence import AnomalyGroup, AnomalyResponse, PriceSpike
from app.utils.date_utils import today_in, utcnow

SPIKE_PERCENT = Decimal("50")
# Livestock entries occasionally reported by mandi feeds; hidden from crop spikes by default.
LIVESTOCK_NAMES = {
    "bull",
    "calf",
    "cow",
    "goat",
    "he buffalo",
    "ox",
    "ram",
    "she buffalo",
    "sheep",
    "pig",
    "buffalo",
    "horse",
}


def anomalies(
    session: Session,
    settings: Settings,
    *,
    days: int = 30,
    min_checks: int = 1,
    category: str | None = None,
    exclude_livestock: bool = True,
) -> AnomalyResponse:
    since = utcnow() - timedelta(days=days)
    offer_stmt = (
        select(
            TraderOfferCheck.market_id,
            Market.name,
            TraderOfferCheck.commodity_id,
            Commodity.name,
            Commodity.kannada_name,
            Commodity.hindi_name,
            Commodity.category,
            TraderOfferCheck.assessment,
            TraderOfferCheck.percentage_difference,
            TraderOfferCheck.created_at,
        )
        .join(Market, Market.id == TraderOfferCheck.market_id)
        .join(Commodity, Commodity.id == TraderOfferCheck.commodity_id)
        .where(TraderOfferCheck.created_at >= since)
    )
    if category:
        offer_stmt = offer_stmt.where(Commodity.category == category)
    if exclude_livestock:
        offer_stmt = offer_stmt.where(func.lower(Commodity.name).not_in(LIVESTOCK_NAMES))
    rows = session.execute(offer_stmt).all()
    groups: dict[tuple[int, int], dict] = {}
    for (
        market_id,
        market_name,
        commodity_id,
        commodity_name,
        kn_name,
        hi_name,
        cat,
        level,
        pct,
        created,
    ) in rows:
        g = groups.setdefault(
            (market_id, commodity_id),
            {
                "market_name": market_name,
                "commodity_name": commodity_name,
                "commodity_kannada_name": kn_name,
                "commodity_hindi_name": hi_name,
                "category": cat,
                "total": 0,
                "low": 0,
                "pcts": [],
                "last": created,
            },
        )
        g["total"] += 1
        g["last"] = max(g["last"], created)
        if level == "unusually_low":
            g["low"] += 1
            if pct is not None:
                g["pcts"].append(pct)
    offer_groups = [
        AnomalyGroup(
            market_id=mid,
            market_name=g["market_name"],
            commodity_id=cid,
            commodity_name=g["commodity_name"],
            commodity_kannada_name=g["commodity_kannada_name"],
            commodity_hindi_name=g["commodity_hindi_name"],
            category=g["category"],
            unusually_low_checks=g["low"],
            total_checks=g["total"],
            median_percent_below=Decimal(statistics.median(g["pcts"])).quantize(Decimal("0.01"))
            if g["pcts"]
            else None,
            last_seen=g["last"],
        )
        for (mid, cid), g in groups.items()
        if g["low"] >= min_checks
    ]
    offer_groups.sort(key=lambda g: g.unusually_low_checks, reverse=True)

    # Day-over-day modal price jumps in official data (possible data errors or shocks).
    today = today_in(settings.timezone)
    lag = (
        func.lag(MarketPrice.modal_price_per_kg)
        .over(
            partition_by=(MarketPrice.market_id, MarketPrice.commodity_id, MarketPrice.variety),
            order_by=MarketPrice.price_date,
        )
        .label("prev")
    )
    inner = (
        select(
            MarketPrice.market_id,
            MarketPrice.commodity_id,
            MarketPrice.variety,
            MarketPrice.price_date,
            MarketPrice.modal_price_per_kg,
            lag,
        )
        .where(
            MarketPrice.price_date >= today - timedelta(days=days), MarketPrice.is_demo.is_(False)
        )
        .subquery()
    )
    change = (inner.c.modal_price_per_kg - inner.c.prev) / inner.c.prev * 100
    spikes_stmt = (
        select(
            inner,
            Market.name,
            Commodity.name,
            Commodity.kannada_name,
            Commodity.hindi_name,
            Commodity.category,
            change.label("chg"),
        )
        .join(Market, Market.id == inner.c.market_id)
        .join(Commodity, Commodity.id == inner.c.commodity_id)
        .where(inner.c.prev > 0, func.abs(change) >= SPIKE_PERCENT)
    )
    if category:
        spikes_stmt = spikes_stmt.where(Commodity.category == category)
    if exclude_livestock:
        spikes_stmt = spikes_stmt.where(func.lower(Commodity.name).not_in(LIVESTOCK_NAMES))
    spikes_rows = session.execute(spikes_stmt.order_by(inner.c.price_date.desc()).limit(50)).all()
    spikes = [
        PriceSpike(
            market_id=r.market_id,
            market_name=r[6],
            commodity_id=r.commodity_id,
            commodity_name=r[7],
            commodity_kannada_name=r[8],
            commodity_hindi_name=r[9],
            category=r[10],
            variety=r.variety,
            price_date=r.price_date,
            modal_price_per_kg=r.modal_price_per_kg,
            previous_modal_price_per_kg=r.prev,
            change_percent=Decimal(r.chg).quantize(Decimal("0.01")),
        )
        for r in spikes_rows
    ]
    return AnomalyResponse(
        days=days,
        offer_groups=offer_groups,
        price_spikes=spikes,
        note="Offer groups count anonymous checks flagged as potential discrepancies; they do "
        "not identify or accuse any trader. Price spikes may be real market moves or "
        "source data errors.",
    )


def admin_dashboard(session: Session, settings: Settings) -> dict:
    today = today_in(settings.timezone)
    stale_cutoff = today - timedelta(days=settings.price_stale_after_days)
    latest_per_market = (
        select(MarketPrice.market_id, func.max(MarketPrice.price_date).label("latest"))
        .where(MarketPrice.is_demo.is_(False))
        .group_by(MarketPrice.market_id)
        .subquery()
    )
    since = utcnow() - timedelta(days=1)

    def count(stmt) -> int:
        return session.scalar(stmt) or 0

    last_ingestion = session.scalar(
        select(IngestionLog).order_by(IngestionLog.started_at.desc()).limit(1)
    )
    return {
        "total_farmers": count(
            select(func.count())
            .select_from(User)
            .where(User.role == UserRole.FARMER, User.deleted_at.is_(None))
        ),
        "verified_farmers": count(
            select(func.count())
            .select_from(User)
            .where(User.role == UserRole.FARMER, User.is_verified.is_(True))
        ),
        "active_subscriptions": count(
            select(func.count()).select_from(Subscription).where(Subscription.is_active.is_(True))
        ),
        "markets_covered": count(select(func.count(func.distinct(MarketPrice.market_id)))),
        "commodities_covered": count(select(func.count(func.distinct(MarketPrice.commodity_id)))),
        "price_records": count(select(func.count()).select_from(MarketPrice)),
        "demo_price_records": count(
            select(func.count()).select_from(MarketPrice).where(MarketPrice.is_demo.is_(True))
        ),
        "stale_markets": count(
            select(func.count())
            .select_from(latest_per_market)
            .where(latest_per_market.c.latest < stale_cutoff)
        ),
        "latest_ingestion": None
        if last_ingestion is None
        else {
            "source": last_ingestion.source,
            "status": last_ingestion.status,
            "started_at": last_ingestion.started_at,
            "completed_at": last_ingestion.completed_at,
            "records_inserted": last_ingestion.records_inserted,
            "records_updated": last_ingestion.records_updated,
            "records_rejected": last_ingestion.records_rejected,
            "error_message": last_ingestion.error_message,
        },
        "sms_last_24h": {
            status: count(
                select(func.count())
                .select_from(SmsLog)
                .where(
                    SmsLog.direction == SmsDirection.OUTBOUND,
                    SmsLog.created_at >= since,
                    SmsLog.delivery_status == status,
                )
            )
            for status in (
                DeliveryStatus.SENT,
                DeliveryStatus.DELIVERED,
                DeliveryStatus.FAILED,
                DeliveryStatus.QUEUED,
                DeliveryStatus.REJECTED,
            )
        },
        "sms_estimated_cost_last_24h": float(
            session.scalar(
                select(func.coalesce(func.sum(SmsLog.estimated_cost), 0)).where(
                    SmsLog.created_at >= since
                )
            )
            or 0
        ),
        "pending_reports": count(
            select(func.count())
            .select_from(PriceReport)
            .where(PriceReport.review_status == ReviewStatus.PENDING)
        ),
        "sms_mode": "live" if settings.sms_enabled else "mock",
    }


def system_health(session: Session, settings: Settings) -> dict:
    ok, detail = check_database(session.get_bind())
    failed_ingestions = (
        session.scalar(
            select(func.count())
            .select_from(IngestionLog)
            .where(
                IngestionLog.status == "failed",
                IngestionLog.started_at >= utcnow() - timedelta(days=1),
            )
        )
        or 0
    )
    latest = session.scalar(
        select(func.max(MarketPrice.price_date)).where(MarketPrice.is_demo.is_(False))
    )
    today = today_in(settings.timezone)
    return {
        "database": {"ok": ok, "detail": detail},
        "data_freshness": {
            "latest_official_price_date": latest,
            "age_days": (today - latest).days if latest else None,
            "is_stale": latest is None or (today - latest).days >= settings.price_stale_after_days,
        },
        "ingestion_failures_last_24h": failed_ingestions,
        "government_api_key_configured": settings.data_gov_configured,
        "sms": {"provider": settings.sms_provider.value, "sending_enabled": settings.sms_enabled},
        "environment": settings.app_env.value,
        "version": settings.app_version,
    }
