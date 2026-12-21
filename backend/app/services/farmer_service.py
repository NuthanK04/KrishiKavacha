"""Farmer profile, preferences, subscriptions, reports and account deletion."""

from __future__ import annotations

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.core.exceptions import ConflictError, NotFoundError
from app.models import (
    Commodity,
    District,
    Market,
    OtpChallenge,
    PriceReport,
    SmsLog,
    Subscription,
    TraderOfferCheck,
    User,
)
from app.schemas.farmer import (
    FarmerProfileOut,
    FarmerProfileUpdate,
    PreferencesOut,
    PreferencesUpdate,
    ReportCreate,
    ReportOut,
    SubscriptionOut,
)
from app.services.audit import audit
from app.services.auth_service import ensure_farmer_records
from app.services.notification_service import set_sms_consent
from app.services.offer_verification import find_reference
from app.utils.date_utils import today_in
from app.utils.phone import mask_phone

MAX_SUBSCRIPTIONS = 30


def profile_out(user: User) -> FarmerProfileOut:
    p = user.farmer_profile
    return FarmerProfileOut(
        user_id=user.id,
        full_name=user.full_name,
        phone_number_masked=mask_phone(user.phone_number),
        state_id=p.state_id if p else None,
        state_name=p.state.name if p and p.state else None,
        district_id=p.district_id if p else None,
        district_name=p.district.name if p and p.district else None,
        village=p.village if p else None,
        preferred_language=p.preferred_language if p else "kn",
        is_verified=user.is_verified,
        created_at=user.created_at,
    )


def update_profile(
    session: Session, settings: Settings, user: User, data: FarmerProfileUpdate
) -> FarmerProfileOut:
    ensure_farmer_records(session, user, timezone=settings.app_timezone)
    profile = user.farmer_profile
    assert profile is not None  # noqa: S101
    if data.full_name is not None:
        user.full_name = data.full_name
    if "district_id" in data.model_fields_set:
        if data.district_id is None:
            profile.district_id = profile.state_id = None
        else:
            district = session.get(District, data.district_id)
            if district is None:
                raise NotFoundError("District not found")
            profile.district_id, profile.state_id = district.id, district.state_id
    if data.village is not None:
        profile.village = data.village
    if data.preferred_language is not None:
        profile.preferred_language = data.preferred_language
    session.flush()
    session.refresh(profile)
    return profile_out(user)


def get_preferences(session: Session, settings: Settings, user: User) -> PreferencesOut:
    ensure_farmer_records(session, user, timezone=settings.app_timezone)
    return PreferencesOut.model_validate(user.notification_preference)


def update_preferences(
    session: Session, settings: Settings, user: User, data: PreferencesUpdate
) -> PreferencesOut:
    ensure_farmer_records(session, user, timezone=settings.app_timezone)
    pref = user.notification_preference
    assert pref is not None  # noqa: S101
    for field in (
        "preferred_language",
        "notification_time",
        "frequency",
        "price_change_threshold",
        "send_last_available",
    ):
        value = getattr(data, field)
        if value is not None:
            setattr(pref, field, value)
    if data.sms_enabled is not None and data.sms_enabled != pref.can_receive_sms:
        set_sms_consent(pref, data.sms_enabled)
        audit(
            session,
            "farmer.sms_consent_" + ("given" if data.sms_enabled else "withdrawn"),
            user_id=user.id,
        )
    session.flush()
    return PreferencesOut.model_validate(pref)


def _subscription_out(sub: Subscription) -> SubscriptionOut:
    return SubscriptionOut(
        id=sub.id,
        commodity_id=sub.commodity_id,
        commodity_name=sub.commodity.name,
        commodity_kannada_name=sub.commodity.kannada_name,
        market_id=sub.market_id,
        market_name=sub.market.name,
        district_name=sub.market.district.name,
        is_active=sub.is_active,
        created_at=sub.created_at,
    )


def list_subscriptions(session: Session, user: User) -> list[SubscriptionOut]:
    subs = session.scalars(
        select(Subscription)
        .where(Subscription.farmer_id == user.id)
        .options(
            selectinload(Subscription.commodity),
            selectinload(Subscription.market).selectinload(Market.district),
        )
        .order_by(Subscription.created_at)
    ).all()
    return [_subscription_out(s) for s in subs]


def create_subscription(
    session: Session, user: User, commodity_id: int, market_id: int
) -> SubscriptionOut:
    if session.get(Commodity, commodity_id) is None:
        raise NotFoundError("Commodity not found")
    if session.get(Market, market_id) is None:
        raise NotFoundError("Market not found")
    existing = session.scalar(
        select(Subscription).where(
            Subscription.farmer_id == user.id,
            Subscription.commodity_id == commodity_id,
            Subscription.market_id == market_id,
        )
    )
    if existing:
        if existing.is_active:
            raise ConflictError("You already follow this crop at this market")
        existing.is_active = True
        session.flush()
        return _subscription_out(existing)
    count = len(list_subscriptions(session, user))
    if count >= MAX_SUBSCRIPTIONS:
        raise ConflictError(f"You can follow at most {MAX_SUBSCRIPTIONS} crop-market pairs")
    sub = Subscription(farmer_id=user.id, commodity_id=commodity_id, market_id=market_id)
    session.add(sub)
    try:
        session.flush()
    except IntegrityError as exc:
        raise ConflictError("You already follow this crop at this market") from exc
    session.refresh(sub)
    return _subscription_out(sub)


def _own_subscription(session: Session, user: User, subscription_id: int) -> Subscription:
    sub = session.get(Subscription, subscription_id)
    if sub is None or sub.farmer_id != user.id:
        raise NotFoundError("Subscription not found")
    return sub


def update_subscription(
    session: Session, user: User, subscription_id: int, is_active: bool
) -> SubscriptionOut:
    sub = _own_subscription(session, user, subscription_id)
    sub.is_active = is_active
    session.flush()
    return _subscription_out(sub)


def delete_subscription(session: Session, user: User, subscription_id: int) -> None:
    session.delete(_own_subscription(session, user, subscription_id))
    session.flush()


def _report_out(report: PriceReport) -> ReportOut:
    return ReportOut(
        id=report.id,
        market_id=report.market_id,
        market_name=report.market.name,
        commodity_id=report.commodity_id,
        commodity_name=report.commodity.name,
        offered_price=report.offered_price,
        reference_price=report.reference_price,
        description=report.description,
        review_status=report.review_status,
        created_at=report.created_at,
    )


def create_report(
    session: Session, settings: Settings, user: User | None, data: ReportCreate
) -> ReportOut:
    if session.get(Market, data.market_id) is None:
        raise NotFoundError("Market not found")
    if session.get(Commodity, data.commodity_id) is None:
        raise NotFoundError("Commodity not found")
    ref, _ = find_reference(
        session,
        market_id=data.market_id,
        commodity_id=data.commodity_id,
        variety=None,
        grade=None,
        on_or_before=today_in(settings.timezone),
        include_demo=False,
    )
    report = PriceReport(
        # Anonymous reports keep no link to the farmer at all.
        farmer_id=None if (data.anonymous or user is None) else user.id,
        market_id=data.market_id,
        commodity_id=data.commodity_id,
        offered_price=data.offered_price_per_kg,
        reference_price=ref.modal_price_per_kg if ref else None,
        description=data.description,
    )
    session.add(report)
    session.flush()
    session.refresh(report)
    return _report_out(report)


def my_reports(session: Session, user: User) -> list[ReportOut]:
    reports = session.scalars(
        select(PriceReport)
        .where(PriceReport.farmer_id == user.id)
        .order_by(PriceReport.created_at.desc())
    ).all()
    return [_report_out(r) for r in reports]


def delete_account(session: Session, user: User) -> None:
    """Erase personal data. Anonymous aggregates (offer checks, reports) are kept unlinked."""
    phone = user.phone_number
    user_id = user.id
    session.execute(
        update(SmsLog)
        .where(SmsLog.farmer_id == user_id)
        .values(phone_number="deleted", farmer_id=None)
    )
    if phone:
        session.execute(
            update(SmsLog).where(SmsLog.phone_number == phone).values(phone_number="deleted")
        )
        session.execute(delete(OtpChallenge).where(OtpChallenge.phone_number == phone))
    session.execute(
        update(TraderOfferCheck).where(TraderOfferCheck.farmer_id == user_id).values(farmer_id=None)
    )
    session.execute(
        update(PriceReport).where(PriceReport.farmer_id == user_id).values(farmer_id=None)
    )
    audit(
        session, "farmer.account_deleted", user_id=None, resource_type="user", resource_id=user_id
    )
    session.delete(user)
    session.flush()
