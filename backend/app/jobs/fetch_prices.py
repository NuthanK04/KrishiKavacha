"""Price ingestion job. Uses a PostgreSQL advisory lock so only one run happens at a time."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.ingestion.collector import collect_live_prices

logger = logging.getLogger(__name__)

LOCK_ID = 7_201_001  # arbitrary, unique per job type


def run_fetch_prices(
    settings: Settings, factory: sessionmaker[Session], *, trigger: str = "scheduled"
) -> list[dict[str, Any]]:
    session = factory()
    try:
        got_lock = session.execute(
            text("SELECT pg_try_advisory_lock(:id)"), {"id": LOCK_ID}
        ).scalar()
        if not got_lock:
            logger.warning("Price ingestion already running; skipping this run")
            return [{"status": "skipped", "reason": "already running"}]
        try:
            logs = collect_live_prices(session, settings, trigger=trigger)
            session.commit()
            return [
                {
                    "id": log.id,
                    "source": log.source,
                    "status": log.status,
                    "fetched": log.records_fetched,
                    "inserted": log.records_inserted,
                    "updated": log.records_updated,
                    "rejected": log.records_rejected,
                    "error": log.error_message,
                }
                for log in logs
            ]
        finally:
            session.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": LOCK_ID})
            session.commit()
    except Exception:
        session.rollback()
        logger.exception("Price ingestion job failed")
        raise
    finally:
        session.close()
