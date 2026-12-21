"""MSG91 provider (Flow API v5).

Sends through ``POST https://control.msg91.com/api/v5/flow`` with the account
``authkey`` header and a DLT-approved template. Indian regulations (TRAI DLT)
require every commercial SMS to match a pre-registered template, so the
message body is not sent as free text: the template's variables are filled
from ``OutgoingSms.variables``. See docs/sms-integration.md for the templates
to register.

NOT YET TESTED against a live MSG91 account. Run it only after registering the
sender ID and templates, and with SMS_ENABLED=true set deliberately.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import httpx

from app.core.config import Settings
from app.integrations.sms.base import DeliveryUpdate, InboundSms, OutgoingSms, SendResult
from app.models.enums import DeliveryStatus

logger = logging.getLogger(__name__)

FLOW_URL = "https://control.msg91.com/api/v5/flow"

# MSG91 delivery report status codes/words -> our statuses.
_DLR_STATUS = {
    "1": DeliveryStatus.DELIVERED,
    "delivered": DeliveryStatus.DELIVERED,
    "2": DeliveryStatus.FAILED,
    "failed": DeliveryStatus.FAILED,
    "16": DeliveryStatus.REJECTED,
    "rejected": DeliveryStatus.REJECTED,
    "8": DeliveryStatus.SENT,
    "sent": DeliveryStatus.SENT,
}


class Msg91Provider:
    name = "msg91"

    def __init__(self, settings: Settings, http: httpx.Client | None = None) -> None:
        self.settings = settings
        self.http = http or httpx.Client(timeout=15.0)

    def _template_id(self, message: OutgoingSms) -> str:
        by_language = {
            "en": self.settings.sms_template_id_en,
            "kn": self.settings.sms_template_id_kn,
            "hi": self.settings.sms_template_id_hi,
        }
        return by_language.get(message.language) or self.settings.sms_template_id_en

    def send(self, message: OutgoingSms) -> SendResult:
        template_id = self._template_id(message)
        if not template_id:
            return SendResult(accepted=False, error="No DLT template ID configured")
        body = {
            "template_id": template_id,
            "short_url": "0",
            "recipients": [{"mobiles": message.to.lstrip("+"), **message.variables}],
        }
        try:
            response = self.http.post(
                FLOW_URL,
                json=body,
                headers={
                    "authkey": self.settings.sms_api_key.get_secret_value(),
                    "accept": "application/json",
                    "content-type": "application/json",
                },
            )
        except httpx.HTTPError as exc:
            return SendResult(accepted=False, error=type(exc).__name__, retryable=True)
        try:
            data = response.json()
        except ValueError:
            data = {}
        if response.status_code == 200 and data.get("type") == "success":
            return SendResult(accepted=True, provider_message_id=str(data.get("message")))
        return SendResult(
            accepted=False,
            error=f"HTTP {response.status_code}: {str(data.get('message', ''))[:200]}",
            retryable=response.status_code >= 500 or response.status_code == 429,
        )

    def parse_delivery_reports(self, payload: Any) -> list[DeliveryUpdate]:
        items = payload.get("data", payload) if isinstance(payload, dict) else payload
        if isinstance(items, dict):
            items = [items]
        updates: list[DeliveryUpdate] = []
        for item in items or []:
            if not isinstance(item, dict):
                continue
            request_id = item.get("requestId") or item.get("request_id")
            reports = item.get("report") or [item]
            for report in reports:
                status = _DLR_STATUS.get(str(report.get("status", "")).lower())
                if not request_id or status is None:
                    continue
                when = report.get("date")
                delivered_at = None
                if when:
                    try:
                        delivered_at = datetime.fromisoformat(str(when))
                    except ValueError:
                        delivered_at = None
                updates.append(
                    DeliveryUpdate(str(request_id), status, delivered_at, report.get("desc"))
                )
        return updates

    def parse_inbound(self, payload: Any) -> list[InboundSms]:
        items = payload if isinstance(payload, list) else [payload]
        messages = []
        for item in items:
            if not isinstance(item, dict):
                continue
            sender = item.get("mobile") or item.get("sender")
            text = item.get("message") or item.get("content")
            message_id = item.get("id") or item.get("requestId") or item.get("message_id")
            if sender and text is not None and message_id:
                messages.append(InboundSms(str(message_id), str(sender), str(text)))
        return messages
