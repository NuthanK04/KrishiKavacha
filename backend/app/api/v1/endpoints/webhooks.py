"""SMS provider webhooks: inbound messages and delivery reports.

Verification: when SMS_WEBHOOK_SECRET is set, each request must carry either
an ``X-Webhook-Signature`` header (hex HMAC-SHA256 of the raw body) or a
``token`` query parameter equal to the secret (for providers that cannot sign).
Without a secret, webhooks are accepted only outside production.
"""

from __future__ import annotations

import hmac
import json
import logging
from typing import Any

from fastapi import APIRouter, Request
from sqlalchemy.dialects.postgresql import insert

from app.core.config import Settings
from app.core.dependencies import DbDep, SettingsDep
from app.core.exceptions import ForbiddenError, UnprocessableError
from app.core.security import verify_signature
from app.integrations.sms.factory import get_webhook_parser
from app.models import WebhookEvent
from app.services.notification_service import apply_delivery_updates
from app.services.sms_commands import handle_inbound
from app.utils.date_utils import utcnow

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhooks/sms", tags=["webhooks"])


def _verify(request: Request, body: bytes, settings: Settings) -> None:
    secret = settings.sms_webhook_secret.get_secret_value()
    if not secret:
        if settings.is_production:
            raise ForbiddenError("Webhook secret not configured")
        return
    token = request.query_params.get("token", "")
    if token and hmac.compare_digest(token, secret):
        return
    if verify_signature(secret, body, request.headers.get("X-Webhook-Signature")):
        return
    raise ForbiddenError("Invalid webhook signature")


async def _payload(request: Request, settings: Settings) -> Any:
    body = await request.body()
    _verify(request, body, settings)
    if request.headers.get("content-type", "").startswith("application/json"):
        try:
            return json.loads(body or b"null")
        except ValueError as exc:
            raise UnprocessableError("Body is not valid JSON") from exc
    return dict((await request.form()).items())


def _first_time(db, provider: str, event_type: str, external_id: str) -> bool:
    stmt = insert(WebhookEvent).values(
        provider=provider,
        event_type=event_type,
        external_id=external_id[:120],
        received_at=utcnow(),
    )
    stmt = stmt.on_conflict_do_nothing(
        index_elements=["provider", "event_type", "external_id"]
    ).returning(WebhookEvent.id)
    return db.execute(stmt).scalar() is not None


@router.post("/incoming")
async def incoming(request: Request, db: DbDep, settings: SettingsDep) -> dict:
    payload = await _payload(request, settings)
    parser = get_webhook_parser(settings)
    processed = duplicates = 0
    replies: list[str] = []
    for message in parser.parse_inbound(payload):
        if not _first_time(db, parser.name, "inbound", message.message_id):
            duplicates += 1
            continue
        reply = handle_inbound(db, settings, message)
        processed += 1
        if reply and not settings.is_production:
            replies.append(reply)
    response: dict[str, Any] = {"processed": processed, "duplicates": duplicates}
    if not settings.is_production:
        response["replies"] = replies  # handy when testing with the mock endpoint
    return response


@router.post("/delivery")
async def delivery(request: Request, db: DbDep, settings: SettingsDep) -> dict:
    payload = await _payload(request, settings)
    parser = get_webhook_parser(settings)
    updates = []
    for update in parser.parse_delivery_reports(payload):
        if _first_time(
            db, parser.name, "delivery", f"{update.provider_message_id}:{update.status}"
        ):
            updates.append(update)
    changed = apply_delivery_updates(db, updates)
    return {"received": len(updates), "updated": changed}
