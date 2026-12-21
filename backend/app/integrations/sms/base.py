"""SMS provider abstraction."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol


@dataclass(frozen=True)
class OutgoingSms:
    to: str  # E.164, e.g. +919876543210
    text: str  # Full rendered text (used by mock and for logs)
    language: str = "en"
    template_key: str = "system"  # e.g. "daily_alert", "otp"
    # Values for the provider's DLT-approved template variables.
    variables: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class SendResult:
    accepted: bool
    provider_message_id: str | None = None
    error: str | None = None
    retryable: bool = False


@dataclass(frozen=True)
class DeliveryUpdate:
    provider_message_id: str
    status: str  # one of DeliveryStatus values
    delivered_at: datetime | None = None
    error: str | None = None


@dataclass(frozen=True)
class InboundSms:
    message_id: str
    sender: str
    text: str
    received_at: datetime | None = None


class SmsProvider(Protocol):
    name: str

    def send(self, message: OutgoingSms) -> SendResult: ...

    def parse_delivery_reports(self, payload: Any) -> list[DeliveryUpdate]: ...

    def parse_inbound(self, payload: Any) -> list[InboundSms]: ...
