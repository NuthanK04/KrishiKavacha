"""Chooses the SMS provider.

Real sending happens only when SMS_ENABLED=true AND a real provider is
configured (Settings validation enforces credentials). Otherwise every message
goes to the mock provider, so the complete flow can be exercised safely.
"""

from __future__ import annotations

from app.core.config import Settings, SmsProvider
from app.integrations.sms.base import SmsProvider as SmsProviderProtocol
from app.integrations.sms.mock_provider import MockSmsProvider
from app.integrations.sms.msg91 import Msg91Provider


def get_sms_provider(settings: Settings) -> SmsProviderProtocol:
    if settings.sms_enabled and settings.sms_provider == SmsProvider.MSG91:
        return Msg91Provider(settings)
    return MockSmsProvider()


def get_webhook_parser(settings: Settings) -> SmsProviderProtocol:
    """Webhook payloads are parsed in the configured provider's format, even when mocked."""
    if settings.sms_provider == SmsProvider.MSG91:
        return Msg91Provider(settings)
    return MockSmsProvider()
