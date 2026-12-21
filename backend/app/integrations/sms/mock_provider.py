"""Mock SMS provider: records messages instead of sending them.

Used by default in development and tests. Messages are kept in memory
(``MockSmsProvider.outbox``) and written to the application log, masked.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any, ClassVar

from app.integrations.sms.base import (
    DeliveryUpdate,
    InboundSms,
    OutgoingSms,
    SendResult,
)
from app.models.enums import DeliveryStatus

logger = logging.getLogger(__name__)

_STATUS_MAP = {
    "delivered": DeliveryStatus.DELIVERED,
    "failed": DeliveryStatus.FAILED,
    "rejected": DeliveryStatus.REJECTED,
    "sent": DeliveryStatus.SENT,
}


class MockSmsProvider:
    name = "mock"
    outbox: ClassVar[list[OutgoingSms]] = []
    # Tests can queue failures: each entry is consumed by one send().
    fail_next: ClassVar[list[SendResult]] = []

    def send(self, message: OutgoingSms) -> SendResult:
        if self.fail_next:
            return self.fail_next.pop(0)
        self.outbox.append(message)
        logger.info(
            "[MOCK SMS] to %s (%s): %s",
            message.to,
            message.template_key,
            message.text if message.template_key != "otp" else "<otp redacted>",
        )
        return SendResult(accepted=True, provider_message_id=f"mock-{uuid.uuid4().hex[:16]}")

    @staticmethod
    def _items(payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return [p for p in payload if isinstance(p, dict)]
        if isinstance(payload, dict):
            data = payload.get("data", payload)
            return data if isinstance(data, list) else [data]
        return []

    def parse_delivery_reports(self, payload: Any) -> list[DeliveryUpdate]:
        updates = []
        for item in self._items(payload):
            message_id = str(item.get("provider_message_id") or item.get("request_id") or "")
            status = _STATUS_MAP.get(str(item.get("status", "")).lower())
            if not message_id or status is None:
                continue
            delivered_at = item.get("delivered_at")
            updates.append(
                DeliveryUpdate(
                    provider_message_id=message_id,
                    status=status,
                    delivered_at=datetime.fromisoformat(delivered_at) if delivered_at else None,
                    error=item.get("error"),
                )
            )
        return updates

    def parse_inbound(self, payload: Any) -> list[InboundSms]:
        messages = []
        for item in self._items(payload):
            sender = item.get("sender") or item.get("from") or item.get("mobile")
            text = item.get("text") or item.get("message") or item.get("content")
            message_id = item.get("message_id") or item.get("id")
            if sender and text is not None and message_id:
                messages.append(InboundSms(str(message_id), str(sender), str(text)))
        return messages
