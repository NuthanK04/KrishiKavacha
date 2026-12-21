from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.database.session import session_scope
from app.models import OtpChallenge, RefreshToken, SmsLog
from app.services.notification_service import retry_failed
from app.utils.date_utils import utcnow

logger = logging.getLogger(__name__)


def run_retries(settings: Settings, factory: sessionmaker[Session]) -> int:
    with session_scope(factory) as session:
        retried = retry_failed(session, settings)
    if retried:
        logger.info("Retried %s failed SMS", retried)
    return retried


def run_retention(settings: Settings, factory: sessionmaker[Session]) -> dict[str, int]:
    """Data retention: remove old SMS logs, used OTPs and expired refresh tokens."""
    now = utcnow()
    with session_scope(factory) as session:
        sms = session.execute(
            delete(SmsLog).where(
                SmsLog.created_at < now - timedelta(days=settings.sms_log_retention_days)
            )
        ).rowcount
        otps = session.execute(
            delete(OtpChallenge).where(OtpChallenge.created_at < now - timedelta(days=1))
        ).rowcount
        tokens = session.execute(
            delete(RefreshToken).where(RefreshToken.expires_at < now - timedelta(days=1))
        ).rowcount
    result = {"sms_logs": sms or 0, "otp_challenges": otps or 0, "refresh_tokens": tokens or 0}
    logger.info("Retention cleanup: %s", result)
    return result
