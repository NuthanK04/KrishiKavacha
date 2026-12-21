"""Collect -> normalize -> validate -> duplicate-safe upsert, with an ingestion log."""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy import literal_column, or_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.exceptions import UpstreamServiceError
from app.ingestion.normalizer import NormalizedPrice, RejectedRecordError, normalize
from app.ingestion.validator import validate
from app.integrations.government.base import RawPriceRecord
from app.models import IngestionLog, MarketPrice
from app.models.enums import IngestionStatus
from app.repositories.reference import ReferenceCache
from app.utils.date_utils import utcnow

logger = logging.getLogger(__name__)

BATCH_SIZE = 500
UPDATABLE = (
    "minimum_price",
    "maximum_price",
    "modal_price",
    "original_unit",
    "normalized_unit",
    "minimum_price_per_kg",
    "maximum_price_per_kg",
    "modal_price_per_kg",
    "source_record_identifier",
)


@dataclass
class IngestionResult:
    fetched: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    rejected: int = 0
    rejection_reasons: Counter[str] = field(default_factory=Counter)
    latest_price_date: date | None = None

    def as_details(self) -> dict[str, Any]:
        return {
            "unchanged": self.unchanged,
            "rejection_reasons": dict(self.rejection_reasons.most_common(20)),
            "latest_price_date": self.latest_price_date.isoformat()
            if self.latest_price_date
            else None,
        }


def _upsert(session: Session, rows: list[dict[str, Any]]) -> tuple[int, int]:
    """Insert new observations; update only rows whose values actually changed."""
    if not rows:
        return 0, 0
    stmt = insert(MarketPrice).values(rows)
    excluded = stmt.excluded
    changed = or_(
        *(getattr(MarketPrice, c).is_distinct_from(getattr(excluded, c)) for c in UPDATABLE)
    )
    stmt = stmt.on_conflict_do_update(
        constraint="uq_market_prices_observation",
        set_={
            **{c: getattr(excluded, c) for c in UPDATABLE},
            "retrieved_at": excluded.retrieved_at,
            "updated_at": utcnow(),
        },
        where=changed,
    ).returning(literal_column("(xmax = 0)").label("inserted"))
    results = session.execute(stmt).scalars().all()
    inserted = sum(1 for r in results if r)
    return inserted, len(results) - inserted


def ingest(
    session: Session,
    records: Iterable[RawPriceRecord],
    *,
    source: str,
    trigger: str = "scheduled",
    today: date,
    is_demo: bool = False,
) -> IngestionLog:
    log = IngestionLog(
        source=source, trigger=trigger, started_at=utcnow(), status=IngestionStatus.RUNNING
    )
    session.add(log)
    session.flush()

    result = IngestionResult()
    cache = ReferenceCache(session)
    retrieved_at = utcnow()
    batch: dict[tuple[Any, ...], dict[str, Any]] = {}

    def flush_batch() -> None:
        inserted, updated = _upsert(session, list(batch.values()))
        result.inserted += inserted
        result.updated += updated
        result.unchanged += len(batch) - inserted - updated
        batch.clear()

    try:
        for raw in records:
            result.fetched += 1
            try:
                price: NormalizedPrice = validate(normalize(raw), today=today)
            except RejectedRecordError as exc:
                result.rejected += 1
                result.rejection_reasons[str(exc).split(":")[0]] += 1
                continue
            state = cache.state(price.state)
            district = cache.district(state, price.district)
            market = cache.market(district, price.market)
            commodity = cache.commodity(price.commodity)
            key = (
                market.id,
                commodity.id,
                price.variety,
                price.grade,
                price.price_date,
                price.source,
            )
            # Later duplicates within one run replace earlier ones (source corrections).
            batch[key] = {
                "market_id": market.id,
                "commodity_id": commodity.id,
                "variety": price.variety,
                "grade": price.grade,
                "minimum_price": price.minimum_price,
                "maximum_price": price.maximum_price,
                "modal_price": price.modal_price,
                "original_unit": price.original_unit,
                "normalized_unit": price.normalized_unit,
                "minimum_price_per_kg": price.minimum_price_per_kg,
                "maximum_price_per_kg": price.maximum_price_per_kg,
                "modal_price_per_kg": price.modal_price_per_kg,
                "price_date": price.price_date,
                "source": price.source,
                "source_record_identifier": price.source_record_identifier,
                "retrieved_at": retrieved_at,
                "is_demo": is_demo,
            }
            if result.latest_price_date is None or price.price_date > result.latest_price_date:
                result.latest_price_date = price.price_date
            if len(batch) >= BATCH_SIZE:
                flush_batch()
        flush_batch()
        log.status = IngestionStatus.PARTIAL if result.rejected else IngestionStatus.SUCCESS
        if result.fetched == 0:
            log.status = IngestionStatus.SUCCESS
    except UpstreamServiceError as exc:
        if batch:
            flush_batch()
        log.status = IngestionStatus.FAILED if result.fetched == 0 else IngestionStatus.PARTIAL
        log.error_message = f"{exc.message} {exc.details or ''}".strip()[:2000]
        logger.error("Ingestion from %s failed: %s", source, log.error_message)
    except Exception as exc:
        session.rollback()
        log = IngestionLog(
            source=source,
            trigger=trigger,
            started_at=log.started_at,
            status=IngestionStatus.FAILED,
            error_message=f"{type(exc).__name__}: {exc}"[:2000],
        )
        session.add(log)
        logger.exception("Ingestion from %s crashed", source)
    log.completed_at = utcnow()
    log.records_fetched = result.fetched
    log.records_inserted = result.inserted
    log.records_updated = result.updated
    log.records_rejected = result.rejected
    log.details = result.as_details()
    session.flush()
    logger.info(
        "Ingestion %s: status=%s fetched=%s inserted=%s updated=%s unchanged=%s rejected=%s",
        source,
        log.status,
        result.fetched,
        result.inserted,
        result.updated,
        result.unchanged,
        result.rejected,
    )
    return log
