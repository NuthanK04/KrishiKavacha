from __future__ import annotations

from fastapi import APIRouter, Request, status

from app.core.dependencies import CurrentUserDep, DbDep, SettingsDep, client_ip
from app.core.rate_limit import limiter
from app.schemas.auth import (
    LoginRequest,
    OtpRequest,
    OtpRequestResponse,
    OtpVerifyRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.schemas.common import Message
from app.services import auth_service
from app.utils.phone import mask_phone

router = APIRouter(prefix="/auth", tags=["auth"])


def _tokens(t: auth_service.Tokens) -> TokenResponse:
    return TokenResponse(
        access_token=t.access_token,
        refresh_token=t.refresh_token,
        expires_in=t.expires_in,
        role=t.role,
    )


@router.post("/register", response_model=OtpRequestResponse, status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest, request: Request, db: DbDep, settings: SettingsDep
) -> OtpRequestResponse:
    limiter.check(f"register:{client_ip(request)}", limit=10, window_seconds=3600)
    issued = auth_service.register_farmer(
        db,
        settings,
        phone=body.phone_number,
        full_name=body.full_name,
        district_id=body.district_id,
        village=body.village,
        language=body.preferred_language,
        sms_consent=body.sms_consent,
    )
    return OtpRequestResponse(
        message=f"Verification code sent to {mask_phone(body.phone_number)}",
        expires_in_seconds=issued.expires_in_seconds,
        debug_otp=issued.debug_otp,
    )


@router.post("/request-otp", response_model=OtpRequestResponse)
def request_otp(
    body: OtpRequest, request: Request, db: DbDep, settings: SettingsDep
) -> OtpRequestResponse:
    limiter.check(f"otp:{client_ip(request)}", limit=20, window_seconds=3600)
    issued = auth_service.request_otp(db, settings, phone=body.phone_number)
    return OtpRequestResponse(
        message=f"Verification code sent to {mask_phone(body.phone_number)}",
        expires_in_seconds=issued.expires_in_seconds,
        debug_otp=issued.debug_otp,
    )


@router.post("/verify-otp", response_model=TokenResponse)
def verify_otp(
    body: OtpVerifyRequest, request: Request, db: DbDep, settings: SettingsDep
) -> TokenResponse:
    limiter.check(f"verify:{client_ip(request)}", limit=30, window_seconds=900)
    return _tokens(auth_service.verify_otp(db, settings, phone=body.phone_number, code=body.code))


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: DbDep, settings: SettingsDep) -> TokenResponse:
    limiter.check(f"login:{client_ip(request)}", limit=10, window_seconds=900)
    limiter.check(f"login:{body.email.lower()}", limit=5, window_seconds=900)
    return _tokens(auth_service.admin_login(db, settings, email=body.email, password=body.password))


@router.post("/refresh", response_model=TokenResponse)
def refresh(body: RefreshRequest, db: DbDep, settings: SettingsDep) -> TokenResponse:
    return _tokens(auth_service.refresh(db, settings, raw_token=body.refresh_token))


@router.post("/logout", response_model=Message)
def logout(body: RefreshRequest, db: DbDep) -> Message:
    auth_service.logout(db, raw_token=body.refresh_token)
    return Message(message="Logged out")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUserDep) -> UserOut:
    out = UserOut.model_validate(user)
    out.phone_number_masked = mask_phone(user.phone_number) or None
    return out
