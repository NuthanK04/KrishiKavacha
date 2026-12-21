from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORMModel
from app.utils.phone import InvalidPhoneNumberError, normalize_indian_mobile

LanguageCode = Literal["en", "kn", "hi"]


class PhoneMixin(BaseModel):
    phone_number: str = Field(examples=["9876543210"])

    @field_validator("phone_number")
    @classmethod
    def _normalize_phone(cls, value: str) -> str:
        try:
            return normalize_indian_mobile(value)
        except InvalidPhoneNumberError as exc:
            raise ValueError(str(exc)) from exc


class RegisterRequest(PhoneMixin):
    full_name: str = Field(min_length=1, max_length=120)
    district_id: int | None = None
    village: str | None = Field(default=None, max_length=120)
    preferred_language: LanguageCode = "kn"
    sms_consent: bool = Field(
        default=False, description="Explicit opt-in to receive SMS price alerts"
    )


class OtpRequest(PhoneMixin):
    pass


class OtpRequestResponse(BaseModel):
    message: str
    expires_in_seconds: int
    # Present only when OTP_DEBUG_ECHO=true in development.
    debug_otp: str | None = None


class OtpVerifyRequest(PhoneMixin):
    code: str = Field(min_length=4, max_length=8, pattern=r"^\d+$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=200)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int
    role: str


class UserOut(ORMModel):
    id: int
    full_name: str | None
    phone_number_masked: str | None = None
    email: str | None
    role: str
    is_active: bool
    is_verified: bool
    created_at: datetime
