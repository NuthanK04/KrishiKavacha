from __future__ import annotations

from datetime import datetime, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.auth import LanguageCode
from app.schemas.common import Num, ORMModel


class FarmerProfileOut(BaseModel):
    user_id: int
    full_name: str | None
    phone_number_masked: str
    state_id: int | None
    state_name: str | None
    district_id: int | None
    district_name: str | None
    village: str | None
    preferred_language: str
    is_verified: bool
    created_at: datetime


class FarmerProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    district_id: int | None = None
    village: str | None = Field(default=None, max_length=120)
    preferred_language: LanguageCode | None = None


class PreferencesOut(ORMModel):
    preferred_language: str
    notification_time: time
    timezone: str
    frequency: str
    price_change_threshold: Num
    send_last_available: bool
    sms_enabled: bool
    consent_at: datetime | None
    unsubscribed_at: datetime | None


class PreferencesUpdate(BaseModel):
    preferred_language: LanguageCode | None = None
    notification_time: time | None = None
    frequency: Literal["daily", "weekly", "on_change"] | None = None
    price_change_threshold: Decimal | None = Field(default=None, ge=1, le=100)
    send_last_available: bool | None = None
    # Setting true records explicit consent; false unsubscribes immediately.
    sms_enabled: bool | None = None


class SubscriptionCreate(BaseModel):
    commodity_id: int
    market_id: int


class SubscriptionUpdate(BaseModel):
    is_active: bool


class SubscriptionOut(BaseModel):
    id: int
    commodity_id: int
    commodity_name: str
    commodity_kannada_name: str | None
    market_id: int
    market_name: str
    district_name: str
    is_active: bool
    created_at: datetime


class UnsubscribeRequest(BaseModel):
    phone_number: str | None = None
    token: str | None = Field(default=None, max_length=128)


class ReportCreate(BaseModel):
    market_id: int
    commodity_id: int
    offered_price_per_kg: Decimal = Field(gt=0, le=Decimal("100000"))
    description: str | None = Field(default=None, max_length=1000)
    anonymous: bool = True


class ReportOut(BaseModel):
    id: int
    market_id: int
    market_name: str
    commodity_id: int
    commodity_name: str
    offered_price: Num
    reference_price: Num | None
    description: str | None
    review_status: str
    created_at: datetime


class ReportReview(BaseModel):
    review_status: Literal["reviewed", "dismissed", "actioned"]
    admin_notes: str | None = Field(default=None, max_length=2000)
