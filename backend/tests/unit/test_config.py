from __future__ import annotations

from datetime import time

import pytest
from pydantic import ValidationError

from app.core.logging import mask_phone_numbers


def test_defaults_are_safe(make_settings) -> None:
    settings = make_settings()
    assert settings.sms_provider == "mock"
    assert settings.sms_enabled is False
    assert settings.timezone.key == "Asia/Kolkata"
    assert settings.daily_sms_time == time(7, 0)


def test_secrets_are_not_printed(make_settings) -> None:
    assert "super-secret-key" not in repr(make_settings(data_gov_api_key="super-secret-key"))


def test_invalid_timezone_rejected(make_settings) -> None:
    with pytest.raises(ValidationError, match="IANA timezone"):
        make_settings(app_timezone="Mars/Olympus")


def test_invalid_log_level_rejected(make_settings) -> None:
    with pytest.raises(ValidationError):
        make_settings(log_level="LOUD")


def test_production_rejects_placeholder_secret(make_settings) -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        make_settings(
            app_env="production",
            debug=False,
            jwt_secret_key="REPLACE_WITH_SECURE_RANDOM_SECRET",
            otp_debug_echo=False,
        )


def test_production_rejects_debug(make_settings) -> None:
    with pytest.raises(ValidationError, match="DEBUG"):
        make_settings(app_env="production", debug=True, jwt_secret_key="x" * 48)


def test_production_rejects_otp_echo(make_settings) -> None:
    with pytest.raises(ValidationError, match="OTP_DEBUG_ECHO"):
        make_settings(
            app_env="production", debug=False, jwt_secret_key="x" * 48, otp_debug_echo=True
        )


def test_sms_enabled_requires_real_provider(make_settings) -> None:
    with pytest.raises(ValidationError, match="real SMS_PROVIDER"):
        make_settings(sms_enabled=True)


def test_sms_enabled_requires_credentials(make_settings) -> None:
    with pytest.raises(ValidationError, match="SMS_API_KEY"):
        make_settings(sms_enabled=True, sms_provider="msg91")


def test_cors_origins_include_extras(make_settings) -> None:
    s = make_settings(extra_cors_origins="https://a.vercel.app/, https://b.in")
    assert s.cors_origins == ["http://localhost:5173", "https://a.vercel.app", "https://b.in"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Farmer 9876543210 registered", "Farmer XXXXXX3210 registered"),
        ("call +91 9876543210", "call XXXXXX3210"),
        ("call +919876543210", "call XXXXXX3210"),
        ("order 12345 qty 500", "order 12345 qty 500"),
        ("price 2200 per quintal", "price 2200 per quintal"),
    ],
)
def test_phone_numbers_masked_in_logs(raw: str, expected: str) -> None:
    assert mask_phone_numbers(raw) == expected
