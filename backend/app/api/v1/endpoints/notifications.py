from __future__ import annotations

import hmac

from fastapi import APIRouter, Request
from sqlalchemy import select

from app.core.dependencies import DbDep, OptionalUserDep, SettingsDep, client_ip
from app.core.exceptions import ForbiddenError, UnprocessableError
from app.core.rate_limit import limiter
from app.models import User
from app.schemas.common import Message
from app.schemas.farmer import UnsubscribeRequest
from app.services.audit import audit
from app.services.notification_service import set_sms_consent, unsubscribe_token
from app.utils.phone import InvalidPhoneNumberError, normalize_indian_mobile

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.post("/unsubscribe", response_model=Message)
def unsubscribe(
    body: UnsubscribeRequest,
    request: Request,
    db: DbDep,
    settings: SettingsDep,
    user: OptionalUserDep,
) -> Message:
    """Stop all SMS alerts immediately.

    Either call it while logged in, or pass the phone number with the unsubscribe
    token from an SMS link. Keypad-phone users can also reply STOP by SMS.
    """
    limiter.check(f"unsub:{client_ip(request)}", limit=20, window_seconds=3600)
    target = user
    if target is None:
        if not body.phone_number or not body.token:
            raise UnprocessableError("Log in, or provide phone_number and token")
        try:
            phone = normalize_indian_mobile(body.phone_number)
        except InvalidPhoneNumberError as exc:
            raise UnprocessableError(str(exc)) from exc
        if not hmac.compare_digest(body.token, unsubscribe_token(settings, phone)):
            raise ForbiddenError("Invalid unsubscribe token")
        target = db.scalar(select(User).where(User.phone_number == phone))
    if target is not None and target.notification_preference is not None:
        set_sms_consent(target.notification_preference, False)
        audit(db, "farmer.sms_consent_withdrawn", user_id=target.id)
    # Same answer whether or not the number exists, to avoid revealing accounts.
    return Message(message="SMS alerts are turned off for this number.")
