"""SMS sending, daily alert composition, delivery tracking and retries.

Guarantees:
- Only verified farmers with explicit consent and no unsubscribe get alerts.
- At most one alert per farmer per period (database-unique deduplication key).
- Demonstration prices are never sent by SMS.
- Every price line carries its real market date; older prices are labelled.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.core.i18n import t
from app.integrations.sms.base import DeliveryUpdate, OutgoingSms
from app.integrations.sms.factory import get_sms_provider
from app.models import MarketPrice, NotificationPreference, SmsLog, Subscription, User
from app.models.enums import DeliveryStatus, NotificationFrequency, SmsDirection, SmsType
from app.utils.date_utils import utcnow
from app.utils.sms_segments import analyze

logger = logging.getLogger(__name__)

MAX_PRICE_AGE_FOR_ALERT_DAYS = 7
RETRYABLE_TYPES = (SmsType.DAILY_ALERT, SmsType.COMMAND_REPLY, SmsType.SYSTEM)


def format_price(value: Decimal) -> str:
    q = value.quantize(Decimal("0.01"))
    return f"{q:.0f}" if q == q.to_integral_value() else f"{q:.2f}"


def send_sms(
    session: Session,
    settings: Settings,
    *,
    to: str,
    text: str,
    message_type: str,
    language: str = "en",
    farmer_id: int | None = None,
    dedup_key: str | None = None,
    variables: dict[str, str] | None = None,
    log_text: str | None = None,
) -> SmsLog | None:
    """Log then send one SMS. Returns None if dedup_key was already used."""
    info = analyze(text)
    values = {
        "farmer_id": farmer_id,
        "phone_number": to,
        "direction": SmsDirection.OUTBOUND,
        "message_type": message_type,
        "message": log_text or text,
        "language": language,
        "encoding": info.encoding,
        "segments": info.segments,
        "estimated_cost": info.cost(settings.sms_cost_per_segment_inr),
        "provider": get_sms_provider(settings).name,
        "delivery_status": DeliveryStatus.QUEUED,
        "retry_count": 0,
        "deduplication_key": dedup_key,
    }
    stmt = insert(SmsLog).values(**values).returning(SmsLog.id)
    if dedup_key:
        stmt = stmt.on_conflict_do_nothing(index_elements=["deduplication_key"])
    log_id = session.execute(stmt).scalar()
    if log_id is None:
        logger.info("Skipping duplicate SMS %s", dedup_key)
        return None
    log = session.get(SmsLog, log_id)
    assert log is not None  # noqa: S101
    _deliver(settings, log, text, variables or {"message": text}, template_key=message_type)
    session.flush()
    return log


def _deliver(
    settings: Settings, log: SmsLog, text: str, variables: dict[str, str], *, template_key: str
) -> None:
    provider = get_sms_provider(settings)
    result = provider.send(
        OutgoingSms(
            to=log.phone_number,
            text=text,
            language=log.language,
            template_key=template_key,
            variables=variables,
        )
    )
    log.provider = provider.name
    if result.accepted:
        log.delivery_status = DeliveryStatus.SENT
        log.provider_message_id = result.provider_message_id
        log.sent_at = utcnow()
        log.error_message = None
    else:
        log.delivery_status = DeliveryStatus.FAILED
        log.error_message = (result.error or "send failed")[:500]


# --------------------------------------------------------------------------- alerts


@dataclass
class AlertLine:
    commodity: str
    price: Decimal
    price_date: date


@dataclass
class MarketBlock:
    market: str
    lines: list[AlertLine] = field(default_factory=list)


@dataclass
class ComposedAlert:
    text: str
    has_today: bool
    has_older: bool
    price_dates: list[date]


def latest_official_price(
    session: Session, market_id: int, commodity_id: int, *, on_or_before: date
) -> MarketPrice | None:
    """Latest non-demo price, preferring the most common variety for that day."""
    return session.scalar(
        select(MarketPrice)
        .where(
            MarketPrice.market_id == market_id,
            MarketPrice.commodity_id == commodity_id,
            MarketPrice.is_demo.is_(False),
            MarketPrice.price_date <= on_or_before,
        )
        .order_by(MarketPrice.price_date.desc(), MarketPrice.variety.asc())
        .limit(1)
    )


def compose_alert(
    session: Session, subscriptions: list[Subscription], language: str, today: date
) -> ComposedAlert | None:
    blocks: dict[int, MarketBlock] = {}
    oldest_allowed = today - timedelta(days=MAX_PRICE_AGE_FOR_ALERT_DAYS)
    for sub in subscriptions:
        price = latest_official_price(session, sub.market_id, sub.commodity_id, on_or_before=today)
        if price is None or price.price_date < oldest_allowed:
            continue
        block = blocks.setdefault(sub.market_id, MarketBlock(market=sub.market.name))
        block.lines.append(
            AlertLine(
                sub.commodity.localized_name(language), price.modal_price_per_kg, price.price_date
            )
        )
    if not blocks:
        return None

    parts = [t(language, "alert_header")]
    all_dates: list[date] = []
    for block in blocks.values():
        parts.append("")
        parts.append(f"{block.market} APMC")
        by_date: dict[date, list[AlertLine]] = defaultdict(list)
        for line in block.lines:
            by_date[line.price_date].append(line)
        for price_date in sorted(by_date, reverse=True):
            label = "date" if price_date == today else "last_available"
            parts.append(f"{t(language, label)}: {price_date.strftime('%d-%m-%Y')}")
            parts.extend(
                t(language, "price_line", commodity=line.commodity, price=format_price(line.price))
                for line in by_date[price_date]
            )
            all_dates.append(price_date)
    parts.append("")
    parts.append(f"{t(language, 'source')}: AGMARKNET")
    parts.append(t(language, "stop_hint"))
    return ComposedAlert(
        text="\n".join(parts),
        has_today=today in all_dates,
        has_older=any(d < today for d in all_dates),
        price_dates=sorted(set(all_dates)),
    )


@dataclass
class AlertRunResult:
    considered: int = 0
    sent: int = 0
    skipped_duplicate: int = 0
    waiting_for_data: int = 0
    no_data: int = 0
    not_due: int = 0
    failed: int = 0


def _eligible_preferences(session: Session) -> list[NotificationPreference]:
    return list(
        session.scalars(
            select(NotificationPreference)
            .join(User, User.id == NotificationPreference.farmer_id)
            .where(
                NotificationPreference.sms_enabled.is_(True),
                NotificationPreference.consent_at.is_not(None),
                NotificationPreference.unsubscribed_at.is_(None),
                User.is_active.is_(True),
                User.is_verified.is_(True),
                User.deleted_at.is_(None),
                User.phone_number.is_not(None),
            )
            .options(selectinload(NotificationPreference.farmer))
        )
    )


def _active_subscriptions(session: Session, farmer_id: int) -> list[Subscription]:
    return list(
        session.scalars(
            select(Subscription)
            .where(Subscription.farmer_id == farmer_id, Subscription.is_active.is_(True))
            .options(selectinload(Subscription.market), selectinload(Subscription.commodity))
        )
    )


def run_daily_alerts(
    session: Session,
    settings: Settings,
    *,
    now: datetime | None = None,
    farmer_ids: list[int] | None = None,
) -> AlertRunResult:
    """Send scheduled alerts that are due. Safe to run every few minutes."""
    now = now or utcnow()
    result = AlertRunResult()
    for pref in _eligible_preferences(session):
        if farmer_ids is not None and pref.farmer_id not in farmer_ids:
            continue
        result.considered += 1
        zone = ZoneInfo(pref.timezone or settings.app_timezone)
        local = now.astimezone(zone)
        today = local.date()
        if pref.frequency == NotificationFrequency.ON_CHANGE:
            result.not_due += 1  # handled by run_change_alerts
            continue
        if pref.frequency == NotificationFrequency.WEEKLY and local.weekday() != 0:
            result.not_due += 1
            continue
        if local.time() < pref.notification_time:
            result.not_due += 1
            continue
        subs = _active_subscriptions(session, pref.farmer_id)
        alert = compose_alert(session, subs, pref.preferred_language, today) if subs else None
        if alert is None:
            result.no_data += 1
            continue
        cutoff = max(pref.notification_time, settings.daily_sms_cutoff_time)
        if not alert.has_today and local.time() < cutoff:
            result.waiting_for_data += 1
            continue
        if not alert.has_today and not pref.send_last_available:
            result.waiting_for_data += 1
            continue
        period = (
            f"{today.isocalendar().year}-W{today.isocalendar().week}"
            if pref.frequency == NotificationFrequency.WEEKLY
            else today.isoformat()
        )
        log = send_sms(
            session,
            settings,
            to=pref.farmer.phone_number or "",
            text=alert.text,
            message_type=SmsType.DAILY_ALERT,
            language=pref.preferred_language,
            farmer_id=pref.farmer_id,
            dedup_key=f"alert:{pref.farmer_id}:{period}",
            variables=_alert_variables(alert),
        )
        if log is None:
            result.skipped_duplicate += 1
        elif log.delivery_status == DeliveryStatus.FAILED:
            result.failed += 1
        else:
            result.sent += 1
    return result


def run_change_alerts(
    session: Session, settings: Settings, *, now: datetime | None = None
) -> AlertRunResult:
    """For on_change subscribers: alert when the latest modal price moved past the threshold."""
    now = now or utcnow()
    result = AlertRunResult()
    for pref in _eligible_preferences(session):
        if pref.frequency != NotificationFrequency.ON_CHANGE:
            continue
        result.considered += 1
        today = now.astimezone(ZoneInfo(pref.timezone)).date()
        for sub in _active_subscriptions(session, pref.farmer_id):
            rows = session.scalars(
                select(MarketPrice)
                .where(
                    MarketPrice.market_id == sub.market_id,
                    MarketPrice.commodity_id == sub.commodity_id,
                    MarketPrice.is_demo.is_(False),
                    MarketPrice.price_date <= today,
                )
                .order_by(MarketPrice.price_date.desc())
                .limit(2)
            ).all()
            if len(rows) < 2 or rows[0].price_date < today - timedelta(days=2):
                continue
            latest, previous = rows
            if previous.modal_price_per_kg == 0:
                continue
            change = (
                (latest.modal_price_per_kg - previous.modal_price_per_kg)
                / previous.modal_price_per_kg
                * 100
            )
            if abs(change) < pref.price_change_threshold:
                continue
            alert = compose_alert(session, [sub], pref.preferred_language, today)
            if alert is None:
                continue
            log = send_sms(
                session,
                settings,
                to=pref.farmer.phone_number or "",
                text=alert.text,
                message_type=SmsType.DAILY_ALERT,
                language=pref.preferred_language,
                farmer_id=pref.farmer_id,
                dedup_key=f"change:{pref.farmer_id}:{sub.id}:{latest.price_date.isoformat()}",
                variables=_alert_variables(alert),
            )
            if log is None:
                result.skipped_duplicate += 1
            else:
                result.sent += 1
    return result


def _alert_variables(alert: ComposedAlert) -> dict[str, str]:
    """Template variables for DLT templates (see docs/sms-integration.md)."""
    lines = alert.text.split("\n")
    body = "\n".join(lines[1:-2]).strip()
    return {"prices": body[:900], "date": alert.price_dates[-1].strftime("%d-%m-%Y")}


# ------------------------------------------------------------------ delivery / retry


def apply_delivery_updates(session: Session, updates: list[DeliveryUpdate]) -> int:
    changed = 0
    for update in updates:
        log = session.scalar(
            select(SmsLog).where(SmsLog.provider_message_id == update.provider_message_id)
        )
        if log is None:
            continue
        # Never move a delivered message back to a worse state.
        if log.delivery_status == DeliveryStatus.DELIVERED:
            continue
        log.delivery_status = update.status
        if update.status == DeliveryStatus.DELIVERED:
            log.delivered_at = update.delivered_at or utcnow()
        if update.error:
            log.error_message = update.error[:500]
        changed += 1
    session.flush()
    return changed


def retry_failed(session: Session, settings: Settings, *, max_age_hours: int = 12) -> int:
    since = utcnow() - timedelta(hours=max_age_hours)
    logs = session.scalars(
        select(SmsLog)
        .where(
            SmsLog.direction == SmsDirection.OUTBOUND,
            SmsLog.delivery_status == DeliveryStatus.FAILED,
            SmsLog.retry_count < settings.sms_max_retries,
            SmsLog.message_type.in_(RETRYABLE_TYPES),
            SmsLog.created_at >= since,
        )
        .with_for_update(skip_locked=True)
    ).all()
    retried = 0
    for log in logs:
        if log.farmer_id is not None and log.message_type == SmsType.DAILY_ALERT:
            pref = session.scalar(
                select(NotificationPreference).where(
                    NotificationPreference.farmer_id == log.farmer_id
                )
            )
            if pref is None or not pref.can_receive_sms:
                continue  # unsubscribed since: never retry
        log.retry_count += 1
        _deliver(
            settings, log, log.message, {"message": log.message}, template_key=log.message_type
        )
        retried += 1
    session.flush()
    return retried


# ------------------------------------------------------------------- unsubscribe


def unsubscribe_token(settings: Settings, phone: str) -> str:
    key = settings.jwt_secret_key.get_secret_value().encode()
    return hmac.new(key, f"unsubscribe:{phone}".encode(), hashlib.sha256).hexdigest()[:32]


def set_sms_consent(pref: NotificationPreference, enabled: bool) -> None:
    if enabled:
        pref.sms_enabled = True
        pref.consent_at = utcnow()
        pref.unsubscribed_at = None
    else:
        pref.sms_enabled = False
        pref.unsubscribed_at = utcnow()


def default_notification_time(settings: Settings) -> time:
    return settings.daily_sms_time
