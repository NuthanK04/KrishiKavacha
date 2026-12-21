"""Two-way SMS: parse farmer commands and build replies from database records.

Commands (case-insensitive, English or local keywords):
    PRICE <crop> <market>          e.g. PRICE TOMATO KOLAR
    CHECK <crop> <market> <Rs/kg>  e.g. CHECK TOMATO KOLAR 8
    HELP
    STOP / START
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.i18n import detect_language, t
from app.integrations.sms.base import InboundSms
from app.models import Commodity, Market, NotificationPreference, SmsLog, User
from app.models.enums import DeliveryStatus, SmsDirection, SmsType
from app.repositories.reference import resolve_commodity, resolve_market
from app.services.notification_service import format_price, send_sms, set_sms_consent
from app.services.offer_verification import find_reference
from app.utils.date_utils import today_in, utcnow
from app.utils.phone import InvalidPhoneNumberError, normalize_indian_mobile

KEYWORDS = {
    "PRICE": {"price", "rate", "bele", "ಬೆಲೆ", "ದರ", "भाव", "दाम"},
    "CHECK": {"check", "verify", "ಪರಿಶೀಲಿಸಿ", "जांच"},
    "HELP": {"help", "ಸಹಾಯ", "मदद", "?"},
    "STOP": {"stop", "unsubscribe", "ನಿಲ್ಲಿಸಿ", "बंद", "stopall"},
    "START": {"start", "subscribe", "ಆರಂಭ", "शुरू"},
}


@dataclass
class ParsedCommand:
    kind: str  # PRICE, CHECK, HELP, STOP, START, INVALID
    commodity: Commodity | None = None
    market: Market | None = None
    price: Decimal | None = None
    error: str | None = None  # i18n key


def _keyword(token: str) -> str | None:
    lowered = token.lower()
    for kind, words in KEYWORDS.items():
        if lowered in words:
            return kind
    return None


def _split_commodity_market(
    session: Session, words: list[str]
) -> tuple[Commodity | None, Market | None]:
    """Try every split point: first part = crop (may be multi-word), rest = market."""
    for i in range(len(words) - 1, 0, -1):
        commodity = resolve_commodity(session, " ".join(words[:i]))
        if commodity is None:
            continue
        market = resolve_market(session, " ".join(words[i:]))
        return commodity, market
    return None, None


def parse(session: Session, text: str) -> ParsedCommand:
    words = re.sub(r"[,;:]+", " ", text.strip()).split()
    if not words:
        return ParsedCommand("INVALID", error="invalid_command")
    kind = _keyword(words[0])
    if kind in {"HELP", "STOP", "START"}:
        return ParsedCommand(kind)
    if kind is None:
        return ParsedCommand("INVALID", error="invalid_command")
    rest = words[1:]
    price = None
    if kind == "CHECK":
        if not rest:
            return ParsedCommand("INVALID", error="invalid_command")
        try:
            price = Decimal(rest[-1].replace("rs", "").replace("₹", ""))
        except InvalidOperation:
            return ParsedCommand("INVALID", error="invalid_command")
        if price <= 0:
            return ParsedCommand("INVALID", error="invalid_command")
        rest = rest[:-1]
    if len(rest) < 2:
        return ParsedCommand("INVALID", error="invalid_command")
    commodity, market = _split_commodity_market(session, rest)
    if commodity is None:
        return ParsedCommand("INVALID", error="unknown_commodity")
    if market is None:
        return ParsedCommand("INVALID", commodity=commodity, error="unknown_market")
    return ParsedCommand(kind, commodity=commodity, market=market, price=price)


def build_reply(session: Session, settings: Settings, command: ParsedCommand, language: str) -> str:
    if command.kind == "HELP":
        return t(language, "help")
    if command.error:
        return t(language, command.error)
    assert command.commodity and command.market  # noqa: S101
    today = today_in(settings.timezone)
    ref, _ = find_reference(
        session,
        market_id=command.market.id,
        commodity_id=command.commodity.id,
        variety=None,
        grade=None,
        on_or_before=today,
        include_demo=False,
    )
    name = command.commodity.localized_name(language)
    if ref is None:
        return t(language, "price_not_found", commodity=name, market=command.market.name)
    date_text = ref.price_date.strftime("%d-%m-%Y")
    if command.kind == "PRICE":
        key = "price_reply" if ref.price_date == today else "price_reply_stale"
        return t(
            language,
            key,
            commodity=name,
            market=command.market.name,
            date=date_text,
            modal=format_price(ref.modal_price_per_kg),
            min=format_price(ref.minimum_price_per_kg or ref.modal_price_per_kg),
            max=format_price(ref.maximum_price_per_kg or ref.modal_price_per_kg),
            source="AGMARKNET",
        )
    assert command.price is not None  # noqa: S101
    modal = ref.modal_price_per_kg
    pct = ((modal - command.price) / modal * 100).quantize(Decimal("1"))
    key = "check_low" if pct >= 10 else ("check_above" if command.price > modal else "check_ok")
    return t(
        language,
        key,
        offer=format_price(command.price),
        modal=format_price(modal),
        percent=pct,
        market=command.market.name,
        date=date_text,
    )


def handle_inbound(session: Session, settings: Settings, message: InboundSms) -> str | None:
    """Process one inbound SMS and send the reply. Returns the reply text."""
    try:
        phone = normalize_indian_mobile(message.sender)
    except InvalidPhoneNumberError:
        return None
    user = session.scalar(select(User).where(User.phone_number == phone))
    pref = user.notification_preference if user else None
    language = (pref.preferred_language if pref else None) or detect_language(message.text)

    session.add(
        SmsLog(
            farmer_id=user.id if user else None,
            phone_number=phone,
            direction=SmsDirection.INBOUND,
            message_type=SmsType.INBOUND,
            message=message.text[:1000],
            language=language,
            provider="inbound",
            provider_message_id=message.message_id,
            delivery_status=DeliveryStatus.RECEIVED,
        )
    )
    session.flush()

    recent = (
        session.scalar(
            select(func.count())
            .select_from(SmsLog)
            .where(
                SmsLog.phone_number == phone,
                SmsLog.direction == SmsDirection.INBOUND,
                SmsLog.created_at >= utcnow() - timedelta(hours=1),
            )
        )
        or 0
    )
    command = parse(session, message.text)

    # STOP is always honoured, even when rate limited.
    if command.kind == "STOP":
        if pref is not None:
            set_sms_consent(pref, False)
        reply = t(language, "stopped")
    elif recent > settings.sms_inbound_rate_limit_per_hour:
        return None  # stay silent to avoid reply loops and cost
    elif command.kind == "START":
        if pref is None or user is None or not user.is_verified:
            reply = t(language, "start_needs_account")
        else:
            set_sms_consent(pref, True)
            reply = t(language, "started")
    else:
        reply = build_reply(session, settings, command, language)

    send_sms(
        session,
        settings,
        to=phone,
        text=reply,
        message_type=SmsType.COMMAND_REPLY,
        language=language,
        farmer_id=user.id if user else None,
        dedup_key=f"reply:{message.message_id}",
    )
    return reply


def preference_for(session: Session, user_id: int) -> NotificationPreference | None:
    return session.scalar(
        select(NotificationPreference).where(NotificationPreference.farmer_id == user_id)
    )
