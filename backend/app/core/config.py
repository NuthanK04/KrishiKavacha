"""Application settings, loaded from environment variables and validated at startup.

Settings are read once (cached) from the process environment and an optional
`.env` file in the backend directory. Invalid or unsafe combinations raise a
`pydantic.ValidationError` so the app refuses to start instead of running
misconfigured.
"""

from __future__ import annotations

from datetime import time
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]

PLACEHOLDER_SECRETS = {"", "REPLACE_WITH_SECURE_RANDOM_SECRET", "changeme", "secret"}


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class SmsProvider(StrEnum):
    MOCK = "mock"
    MSG91 = "msg91"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "KrishiKavach"
    app_version: str = "1.0.0"
    app_env: Environment = Environment.DEVELOPMENT
    debug: bool = False
    log_level: str = "INFO"

    # Database (used from Phase 3)
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/krishikavach"

    # Authentication (used from Phase 5)
    jwt_secret_key: SecretStr = SecretStr("REPLACE_WITH_SECURE_RANDOM_SECRET")
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, gt=0, le=1440)
    refresh_token_expire_days: int = Field(default=7, gt=0, le=90)

    # Government data (Open Government Data Platform India)
    data_gov_api_key: SecretStr = SecretStr("")
    data_gov_resource_id: str = "9ef84268-d588-465a-a308-a864a43d0070"
    data_gov_base_url: str = "https://api.data.gov.in"
    # Keyless AGMARKNET mirror fallback used when DATA_GOV_API_KEY is empty.
    mandi_api_enabled: bool = True
    mandi_api_base_url: str = "https://mandi-api.onrender.com"
    mandi_api_timeout_seconds: float = Field(default=45.0, gt=0, le=120)

    # SMS — mock and disabled by default; real sending needs explicit configuration.
    sms_provider: SmsProvider = SmsProvider.MOCK
    sms_enabled: bool = False
    sms_api_key: SecretStr = SecretStr("")
    sms_sender_id: str = ""
    sms_template_id_en: str = ""
    sms_template_id_kn: str = ""
    sms_template_id_hi: str = ""
    sms_webhook_secret: SecretStr = SecretStr("")

    redis_url: str = "redis://localhost:6379/0"

    # Scheduling
    app_timezone: str = "Asia/Kolkata"
    price_fetch_interval_minutes: int = Field(default=60, ge=5, le=1440)
    daily_sms_time: time = time(7, 0)

    frontend_url: str = "http://localhost:5173"
    # Extra comma-separated CORS origins (e.g. a Vercel preview URL).
    extra_cors_origins: str = ""

    # OTP
    otp_length: int = Field(default=6, ge=4, le=8)
    otp_expire_minutes: int = Field(default=5, ge=1, le=30)
    otp_max_attempts: int = Field(default=5, ge=1, le=10)
    otp_max_requests_per_hour: int = Field(default=5, ge=1, le=50)
    # Development only: echo the OTP in the API response so the flow can be tested
    # without SMS. Refused in production.
    otp_debug_echo: bool = False

    # Bootstrap administrator (created by `python -m app.database.seed`)
    admin_email: str = ""
    admin_password: SecretStr = SecretStr("")

    # Government ingestion
    data_gov_page_size: int = Field(default=500, ge=1, le=1000)
    data_gov_max_pages: int = Field(default=200, ge=1, le=5000)
    data_gov_states: str = "Karnataka"
    data_gov_timeout_seconds: float = Field(default=30.0, gt=0, le=120)

    # Price freshness: prices older than this many days are flagged stale.
    price_stale_after_days: int = Field(default=2, ge=1, le=30)
    # Daily SMS: if today's prices are missing, wait until this time before
    # sending clearly dated last-available prices.
    daily_sms_cutoff_time: time = time(10, 0)
    sms_cost_per_segment_inr: float = Field(default=0.20, ge=0)
    sms_max_retries: int = Field(default=3, ge=0, le=10)
    sms_inbound_rate_limit_per_hour: int = Field(default=20, ge=1, le=500)

    # Retention
    sms_log_retention_days: int = Field(default=365, ge=30)

    @field_validator("log_level")
    @classmethod
    def _valid_log_level(cls, value: str) -> str:
        level = value.upper()
        if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"LOG_LEVEL must be a standard logging level, got {value!r}")
        return level

    @field_validator("app_timezone")
    @classmethod
    def _valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(
                f"APP_TIMEZONE {value!r} is not a known IANA timezone "
                "(on Windows, make sure the 'tzdata' package is installed)"
            ) from exc
        return value

    @field_validator("data_gov_base_url", "mandi_api_base_url", "frontend_url")
    @classmethod
    def _strip_trailing_slash(cls, value: str) -> str:
        return value.rstrip("/")

    @model_validator(mode="after")
    def _check_environment_safety(self) -> Settings:
        if self.is_production:
            if self.debug:
                raise ValueError("DEBUG must be false in production")
            if self.jwt_secret_key.get_secret_value() in PLACEHOLDER_SECRETS:
                raise ValueError("JWT_SECRET_KEY must be set to a real secret in production")
            if len(self.jwt_secret_key.get_secret_value()) < 32:
                raise ValueError("JWT_SECRET_KEY must be at least 32 characters in production")
            if self.otp_debug_echo:
                raise ValueError("OTP_DEBUG_ECHO must be false in production")
            if self.sms_enabled and not self.sms_webhook_secret.get_secret_value():
                raise ValueError("SMS_WEBHOOK_SECRET is required in production when SMS is on")
        if self.sms_enabled:
            if self.sms_provider == SmsProvider.MOCK:
                raise ValueError("SMS_ENABLED=true requires a real SMS_PROVIDER, not 'mock'")
            if not self.sms_api_key.get_secret_value() or not self.sms_sender_id:
                raise ValueError("SMS_ENABLED=true requires SMS_API_KEY and SMS_SENDER_ID")
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == Environment.PRODUCTION

    @property
    def timezone(self) -> ZoneInfo:
        return ZoneInfo(self.app_timezone)

    @property
    def data_gov_configured(self) -> bool:
        return bool(self.data_gov_api_key.get_secret_value())

    @property
    def live_source_configured(self) -> bool:
        return self.data_gov_configured or self.mandi_api_enabled

    @property
    def cors_origins(self) -> list[str]:
        extra = [o.strip().rstrip("/") for o in self.extra_cors_origins.split(",") if o.strip()]
        return [self.frontend_url, *extra]

    @property
    def ingestion_states(self) -> list[str]:
        return [s.strip() for s in self.data_gov_states.split(",") if s.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
