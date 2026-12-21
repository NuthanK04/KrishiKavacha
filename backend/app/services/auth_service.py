"""Farmer OTP authentication, admin password login and token lifecycle."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import (
    ConflictError,
    NotFoundError,
    RateLimitedError,
    UnauthorizedError,
)
from app.core.i18n import t
from app.core.security import (
    create_access_token,
    generate_otp,
    hash_otp,
    new_refresh_token,
    sha256_hex,
    verify_password,
)
from app.models import (
    District,
    FarmerProfile,
    NotificationPreference,
    OtpChallenge,
    RefreshToken,
    User,
)
from app.models.enums import SmsType, UserRole
from app.services.audit import audit
from app.services.notification_service import send_sms
from app.utils.date_utils import utcnow


@dataclass(frozen=True)
class Tokens:
    access_token: str
    refresh_token: str
    expires_in: int
    role: str


@dataclass(frozen=True)
class OtpIssued:
    expires_in_seconds: int
    debug_otp: str | None


def _issue_tokens(
    session: Session, settings: Settings, user: User, family_id: str | None = None
) -> Tokens:
    raw = new_refresh_token()
    session.add(
        RefreshToken(
            user_id=user.id,
            token_hash=sha256_hex(raw),
            family_id=family_id or secrets.token_hex(16),
            expires_at=utcnow() + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    session.flush()
    return Tokens(
        access_token=create_access_token(settings, user_id=user.id, role=user.role),
        refresh_token=raw,
        expires_in=settings.access_token_expire_minutes * 60,
        role=user.role,
    )


def ensure_farmer_records(
    session: Session,
    user: User,
    *,
    language: str = "kn",
    district_id: int | None = None,
    village: str | None = None,
    sms_consent: bool = False,
    timezone: str = "Asia/Kolkata",
) -> None:
    if user.farmer_profile is None:
        state_id = None
        if district_id is not None:
            district = session.get(District, district_id)
            if district is None:
                raise NotFoundError("District not found")
            state_id = district.state_id
        user.farmer_profile = FarmerProfile(
            state_id=state_id,
            district_id=district_id,
            village=village,
            preferred_language=language,
        )
    if user.notification_preference is None:
        user.notification_preference = NotificationPreference(
            preferred_language=language,
            timezone=timezone,
            sms_enabled=sms_consent,
            consent_at=utcnow() if sms_consent else None,
        )
    session.flush()


def register_farmer(
    session: Session,
    settings: Settings,
    *,
    phone: str,
    full_name: str,
    district_id: int | None,
    village: str | None,
    language: str,
    sms_consent: bool,
) -> OtpIssued:
    user = session.scalar(select(User).where(User.phone_number == phone))
    if user is not None and user.is_verified:
        raise ConflictError("This mobile number is already registered. Please log in.")
    if user is None:
        user = User(
            full_name=full_name,
            phone_number=phone,
            role=UserRole.FARMER,
            is_active=True,
            is_verified=False,
        )
        session.add(user)
        session.flush()
    else:
        user.full_name = full_name
    ensure_farmer_records(
        session,
        user,
        language=language,
        district_id=district_id,
        village=village,
        sms_consent=sms_consent,
        timezone=settings.app_timezone,
    )
    audit(session, "farmer.register", user_id=user.id, resource_type="user", resource_id=user.id)
    return request_otp(session, settings, phone=phone, language=language)


def request_otp(
    session: Session, settings: Settings, *, phone: str, language: str | None = None
) -> OtpIssued:
    since = utcnow() - timedelta(hours=1)
    recent = session.scalar(
        select(func.count())
        .select_from(OtpChallenge)
        .where(OtpChallenge.phone_number == phone, OtpChallenge.created_at >= since)
    )
    if (recent or 0) >= settings.otp_max_requests_per_hour:
        raise RateLimitedError("Too many OTP requests for this number. Try again in an hour.")

    # Invalidate older open challenges for this number.
    session.execute(
        update(OtpChallenge)
        .where(OtpChallenge.phone_number == phone, OtpChallenge.consumed_at.is_(None))
        .values(consumed_at=utcnow())
    )
    code = generate_otp(settings.otp_length)
    session.add(
        OtpChallenge(
            phone_number=phone,
            code_hash=hash_otp(settings, phone, code),
            expires_at=utcnow() + timedelta(minutes=settings.otp_expire_minutes),
        )
    )
    user = session.scalar(select(User).where(User.phone_number == phone))
    lang = language or (
        user.farmer_profile.preferred_language if user and user.farmer_profile else "en"
    )
    text = t(lang, "otp", code=code, minutes=settings.otp_expire_minutes)
    send_sms(
        session,
        settings,
        to=phone,
        text=text,
        message_type=SmsType.OTP,
        language=lang,
        farmer_id=user.id if user else None,
        variables={"otp": code},
        log_text=f"[OTP redacted, {settings.otp_length} digits]",
    )
    session.flush()
    return OtpIssued(
        expires_in_seconds=settings.otp_expire_minutes * 60,
        debug_otp=code if settings.otp_debug_echo and not settings.is_production else None,
    )


def verify_otp(session: Session, settings: Settings, *, phone: str, code: str) -> Tokens:
    challenge = session.scalar(
        select(OtpChallenge)
        .where(OtpChallenge.phone_number == phone, OtpChallenge.consumed_at.is_(None))
        .order_by(OtpChallenge.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    if challenge is None or challenge.expires_at <= utcnow():
        raise UnauthorizedError("OTP expired or not found. Request a new code.")
    if challenge.attempts >= settings.otp_max_attempts:
        challenge.consumed_at = utcnow()
        raise UnauthorizedError("Too many wrong attempts. Request a new code.")
    challenge.attempts += 1
    if not secrets.compare_digest(challenge.code_hash, hash_otp(settings, phone, code)):
        session.flush()
        remaining = settings.otp_max_attempts - challenge.attempts
        # Commit the attempt count even though the request fails.
        session.commit()
        raise UnauthorizedError(f"Incorrect code. {max(remaining, 0)} attempt(s) left.")
    challenge.consumed_at = utcnow()

    user = session.scalar(select(User).where(User.phone_number == phone))
    if user is None:
        user = User(phone_number=phone, role=UserRole.FARMER, is_active=True)
        session.add(user)
        session.flush()
    if not user.is_active or user.deleted_at is not None:
        raise UnauthorizedError("This account is inactive.")
    user.is_verified = True
    if user.role == UserRole.FARMER:
        ensure_farmer_records(session, user, timezone=settings.app_timezone)
    audit(session, "auth.otp_login", user_id=user.id, resource_type="user", resource_id=user.id)
    return _issue_tokens(session, settings, user)


def admin_login(session: Session, settings: Settings, *, email: str, password: str) -> Tokens:
    user = session.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if user is None or not verify_password(password, user.password_hash) or not user.is_active:
        raise UnauthorizedError("Incorrect email or password")
    audit(
        session, "auth.password_login", user_id=user.id, resource_type="user", resource_id=user.id
    )
    return _issue_tokens(session, settings, user)


def refresh(session: Session, settings: Settings, *, raw_token: str) -> Tokens:
    token = session.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == sha256_hex(raw_token))
        .with_for_update()
    )
    if token is None:
        raise UnauthorizedError("Invalid refresh token")
    if token.revoked_at is not None:
        # Reuse of a rotated token: assume theft, revoke the whole family.
        session.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == token.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )
        audit(session, "auth.refresh_reuse_detected", user_id=token.user_id)
        session.commit()
        raise UnauthorizedError("Refresh token already used. Please log in again.")
    if token.expires_at <= utcnow():
        raise UnauthorizedError("Refresh token expired. Please log in again.")
    user = session.get(User, token.user_id)
    if user is None or not user.is_active or user.deleted_at is not None:
        raise UnauthorizedError("Account not found or inactive")
    token.revoked_at = utcnow()
    return _issue_tokens(session, settings, user, family_id=token.family_id)


def logout(session: Session, *, raw_token: str) -> None:
    token = session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == sha256_hex(raw_token))
    )
    if token is None:
        return
    session.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == token.family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    audit(session, "auth.logout", user_id=token.user_id)
