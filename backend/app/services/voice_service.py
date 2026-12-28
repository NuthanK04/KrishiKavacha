"""Voice enquiry: text -> intent -> database price -> spoken-style answer.

The speech layers (speech-to-text and text-to-speech) are pluggable and not yet
connected to a provider. This module handles the transcribed text, so the
grounding rule is enforced here: every number in an answer comes from a
database record. No language model is used to produce prices.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.i18n import detect_language, t
from app.database.seed import normalize_alias
from app.models import Commodity, CommodityAlias, District, Market
from app.services.notification_service import format_price
from app.services.offer_verification import find_reference
from app.utils.date_utils import today_in

# Local-script and modern names for places whose AGMARKNET names differ.
PLACE_ALIASES: dict[str, tuple[str, ...]] = {
    "ಕೋಲಾರ": ("kolar",),
    "ಬೆಂಗಳೂರು": ("bangalore", "bengaluru", "binny mill"),
    "bengaluru": ("bangalore", "binny mill"),
    "ಮೈಸೂರು": ("mysore", "mysuru"),
    "mysuru": ("mysore",),
    "ಮಂಡ್ಯ": ("mandya",),
    "ಚಿಕ್ಕಬಳ್ಳಾಪುರ": ("chikkaballapur", "chickkaballapura", "chikkaballapura"),
    "ಹಾಸನ": ("hassan",),
    "ತುಮಕೂರು": ("tumkur", "tumakuru"),
    "tumakuru": ("tumkur",),
    "ಧಾರವಾಡ": ("dharwar", "dharwad"),
    "ಹುಬ್ಬಳ್ಳಿ": ("hubli", "hubballi"),
    "hubballi": ("hubli",),
    "ಬೆಳಗಾವಿ": ("belgaum", "belagavi"),
    "belagavi": ("belgaum",),
    "ಶಿವಮೊಗ್ಗ": ("shimoga", "shivamogga"),
    "shivamogga": ("shimoga",),
    "ದಾವಣಗೆರೆ": ("davangere", "davanagere"),
    "ಚಿತ್ರದುರ್ಗ": ("chitradurga",),
    "ಬಾಗಲಕೋಟೆ": ("bagalkot", "bagalkote"),
    "ವಿಜಯಪುರ": ("bijapur", "vijayapura"),
    "vijayapura": ("bijapur",),
}


@dataclass
class VoiceAnswer:
    text: str
    language: str
    intent: str
    commodity_id: int | None
    market_id: int | None
    price_date: date | None
    grounded: bool


def _find_commodity(session: Session, text: str) -> Commodity | None:
    lowered = normalize_alias(text)
    aliases = session.execute(select(CommodityAlias.alias, CommodityAlias.commodity_id)).all()
    best = None
    for alias, commodity_id in aliases:
        if len(alias) >= 3 and alias in lowered and (best is None or len(alias) > len(best[0])):
            best = (alias, commodity_id)
    return session.get(Commodity, best[1]) if best else None


def _core_market_name(name: str) -> str:
    """Strip common 'APMC' prefixes/suffixes so 'Kolar APMC' matches 'kolar'."""
    value = normalize_alias(name)
    if value.endswith(" apmc"):
        value = value[:-5].strip()
    if value.startswith("apmc "):
        value = value[5:].strip()
    return value


def _find_market(session: Session, text: str) -> Market | None:
    lowered = normalize_alias(text)
    candidates: list[str] = []
    for local, names in PLACE_ALIASES.items():
        if local in lowered:
            candidates.extend(names)
    markets = session.execute(
        select(Market, District.name).join(District).where(Market.is_active.is_(True))
    ).all()
    for market, _district in sorted(markets, key=lambda r: -len(_core_market_name(r[0].name))):
        name = market.name.lower()
        core = _core_market_name(name)
        if (
            name in lowered
            or (len(core) >= 3 and core in lowered)
            or any(c in (name, core) or name.startswith(c) for c in candidates)
        ):
            return market
    for market, district_name in sorted(markets, key=lambda r: r[0].name):
        if district_name.lower() in lowered or district_name.lower() in candidates:
            return market
    return None


def answer(
    session: Session, settings: Settings, text: str, language: str | None = None
) -> VoiceAnswer:
    lang = language or detect_language(text)
    commodity = _find_commodity(session, text)
    market = _find_market(session, text)
    if commodity is None:
        return VoiceAnswer(
            t(lang, "unknown_commodity"),
            lang,
            "price_query",
            None,
            market.id if market else None,
            None,
            False,
        )
    if market is None:
        return VoiceAnswer(
            t(lang, "unknown_market"), lang, "price_query", commodity.id, None, None, False
        )
    today = today_in(settings.timezone)
    ref, _ = find_reference(
        session,
        market_id=market.id,
        commodity_id=commodity.id,
        variety=None,
        grade=None,
        on_or_before=today,
        include_demo=False,
    )
    name = commodity.localized_name(lang)
    if ref is None:
        return VoiceAnswer(
            t(lang, "price_not_found", commodity=name, market=market.name),
            lang,
            "price_query",
            commodity.id,
            market.id,
            None,
            False,
        )
    key = "price_reply" if ref.price_date == today else "price_reply_stale"
    text_out = t(
        lang,
        key,
        commodity=name,
        market=market.name,
        date=ref.price_date.strftime("%d-%m-%Y"),
        modal=format_price(ref.modal_price_per_kg),
        min=format_price(ref.minimum_price_per_kg or ref.modal_price_per_kg),
        max=format_price(ref.maximum_price_per_kg or ref.modal_price_per_kg),
        source="AGMARKNET",
    )
    return VoiceAnswer(text_out, lang, "price_query", commodity.id, market.id, ref.price_date, True)
