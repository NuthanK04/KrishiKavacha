from __future__ import annotations

import logging
from dataclasses import asdict

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.database.session import session_scope
from app.services.notification_service import run_change_alerts, run_daily_alerts

logger = logging.getLogger(__name__)


def run_alerts(settings: Settings, factory: sessionmaker[Session]) -> dict:
    """Runs every few minutes; deduplication keys make repeated runs harmless."""
    with session_scope(factory) as session:
        daily = run_daily_alerts(session, settings)
        change = run_change_alerts(session, settings)
    result = {"daily": asdict(daily), "on_change": asdict(change)}
    if daily.sent or change.sent or daily.failed:
        logger.info("Alerts run: %s", result)
    return result
