"""Reference data seeding (idempotent).

Seeds the state of Karnataka, the initial commodity list with Kannada and Hindi
names, and the aliases used to match source spellings and SMS keywords.

Districts and APMC markets are NOT seeded: they are created from official
source records during ingestion, so their names match the source exactly.

Run:  python -m app.database.seed
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.models import Commodity, CommodityAlias, State, User
from app.models.enums import CommodityCategory as Cat
from app.models.enums import UserRole

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CommoditySeed:
    name: str
    kannada: str
    hindi: str
    category: Cat
    # Extra aliases: AGMARKNET spellings, transliterations, local words.
    aliases: tuple[str, ...] = field(default_factory=tuple)


COMMODITIES: tuple[CommoditySeed, ...] = (
    # Vegetables
    CommoditySeed("Tomato", "ಟೊಮೇಟೊ", "टमाटर", Cat.VEGETABLE, ("tamatar", "tomoto", "tamota")),
    CommoditySeed("Onion", "ಈರುಳ್ಳಿ", "प्याज", Cat.VEGETABLE, ("eerulli", "erulli", "pyaz", "pyaj")),
    CommoditySeed("Potato", "ಆಲೂಗಡ್ಡೆ", "आलू", Cat.VEGETABLE, ("aloo", "alugadde")),
    CommoditySeed("Carrot", "ಕ್ಯಾರೆಟ್", "गाजर", Cat.VEGETABLE, ("gajar",)),
    CommoditySeed("Beans", "ಬೀನ್ಸ್", "बीन्स", Cat.VEGETABLE, ("french beans", "beans(whole)")),
    CommoditySeed("Cabbage", "ಎಲೆಕೋಸು", "पत्ता गोभी", Cat.VEGETABLE, ("elekosu", "patta gobhi")),
    CommoditySeed("Cauliflower", "ಹೂಕೋಸು", "फूलगोभी", Cat.VEGETABLE, ("hookosu", "phool gobhi")),
    CommoditySeed("Brinjal", "ಬದನೆಕಾಯಿ", "बैंगन", Cat.VEGETABLE, ("badane", "badanekai", "baingan")),
    CommoditySeed(
        "Green Chilli",
        "ಹಸಿಮೆಣಸಿನಕಾಯಿ",
        "हरी मिर्च",
        Cat.VEGETABLE,
        ("chilli", "green chillies", "menasinakai", "hari mirch"),
    ),
    CommoditySeed(
        "Cucumber",
        "ಸೌತೆಕಾಯಿ",
        "खीरा",
        Cat.VEGETABLE,
        ("cucumbar(kheera)", "cucumbar", "kheera", "southekai"),
    ),
    CommoditySeed(
        "Capsicum",
        "ದೊಣ್ಣೆ ಮೆಣಸಿನಕಾಯಿ",
        "शिमला मिर्च",
        Cat.VEGETABLE,
        ("shimla mirch", "donne menasinakai"),
    ),
    CommoditySeed("Beetroot", "ಬೀಟ್ರೂಟ್", "चुकंदर", Cat.VEGETABLE, ("beet root", "chukandar")),
    CommoditySeed("Garlic", "ಬೆಳ್ಳುಳ್ಳಿ", "लहसुन", Cat.SPICE, ("bellulli", "lahsun")),
    CommoditySeed(
        "Ginger", "ಶುಂಠಿ", "अदरक", Cat.SPICE, ("ginger(green)", "ginger(dry)", "shunti", "adrak")
    ),
    # Fruits
    CommoditySeed("Banana", "ಬಾಳೆಹಣ್ಣು", "केला", Cat.FRUIT, ("banana - green", "balehannu", "kela")),
    CommoditySeed("Mango", "ಮಾವಿನಹಣ್ಣು", "आम", Cat.FRUIT, ("mango (raw-ripe)", "mavinahannu", "aam")),
    CommoditySeed("Apple", "ಸೇಬು", "सेब", Cat.FRUIT, ("sebu", "seb")),
    CommoditySeed("Grapes", "ದ್ರಾಕ್ಷಿ", "अंगूर", Cat.FRUIT, ("draksha", "angoor")),
    CommoditySeed(
        "Watermelon", "ಕಲ್ಲಂಗಡಿ", "तरबूज", Cat.FRUIT, ("water melon", "kallangadi", "tarbooj")
    ),
    CommoditySeed("Papaya", "ಪಪ್ಪಾಯಿ", "पपीता", Cat.FRUIT, ("pappayi", "papita")),
    CommoditySeed("Orange", "ಕಿತ್ತಳೆ", "संतरा", Cat.FRUIT, ("kittale", "santra")),
    CommoditySeed("Pomegranate", "ದಾಳಿಂಬೆ", "अनार", Cat.FRUIT, ("dalimbe", "anar")),
    # Grains, oilseeds, pulses
    CommoditySeed("Rice", "ಅಕ್ಕಿ", "चावल", Cat.GRAIN, ("akki", "chawal")),
    CommoditySeed("Paddy", "ಭತ್ತ", "धान", Cat.GRAIN, ("paddy(dhan)(common)", "bhatta", "dhan")),
    CommoditySeed("Wheat", "ಗೋಧಿ", "गेहूं", Cat.GRAIN, ("godhi", "gehun")),
    CommoditySeed("Maize", "ಮೆಕ್ಕೆಜೋಳ", "मक्का", Cat.GRAIN, ("mekkejola", "makka", "corn")),
    CommoditySeed("Ragi", "ರಾಗಿ", "रागी", Cat.GRAIN, ("ragi (finger millet)", "finger millet")),
    CommoditySeed(
        "Groundnut",
        "ಕಡಲೆಕಾಯಿ",
        "मूंगफली",
        Cat.OILSEED,
        ("groundnut pods (raw)", "kadalekai", "moongphali"),
    ),
    CommoditySeed(
        "Tur",
        "ತೊಗರಿ",
        "अरहर",
        Cat.PULSE,
        ("arhar (tur/red gram)(whole)", "red gram", "togari", "arhar", "toor"),
    ),
    CommoditySeed(
        "Bengal Gram",
        "ಕಡಲೆ",
        "चना",
        Cat.PULSE,
        ("bengal gram(gram)(whole)", "chana", "kadale", "gram"),
    ),
    CommoditySeed(
        "Green Gram", "ಹೆಸರು", "मूंग", Cat.PULSE, ("green gram (moong)(whole)", "moong", "hesaru")
    ),
)


def normalize_alias(value: str) -> str:
    return " ".join(value.strip().lower().split())


def seed_reference_data(session: Session) -> dict[str, int]:
    created = {"states": 0, "commodities": 0, "aliases": 0}

    if not session.scalar(select(State).where(State.name == "Karnataka")):
        session.add(State(name="Karnataka", code="KA"))
        created["states"] += 1

    existing_aliases = set(session.scalars(select(CommodityAlias.alias)))
    for seed in COMMODITIES:
        commodity = session.scalar(select(Commodity).where(Commodity.name == seed.name))
        if commodity is None:
            commodity = Commodity(
                name=seed.name,
                kannada_name=seed.kannada,
                hindi_name=seed.hindi,
                category=seed.category,
            )
            session.add(commodity)
            session.flush()
            created["commodities"] += 1
        candidates = [
            (seed.name, "en"),
            (seed.kannada, "kn"),
            (seed.hindi, "hi"),
            *((alias, "en") for alias in seed.aliases),
        ]
        for alias, language in candidates:
            key = normalize_alias(alias)
            if key and key not in existing_aliases:
                session.add(CommodityAlias(commodity_id=commodity.id, alias=key, language=language))
                existing_aliases.add(key)
                created["aliases"] += 1
    session.flush()
    return created


def ensure_admin(session: Session, settings: Settings) -> bool:
    """Create the bootstrap admin from ADMIN_EMAIL / ADMIN_PASSWORD if both are set."""
    password = settings.admin_password.get_secret_value()
    if not settings.admin_email or not password:
        return False
    email = settings.admin_email.strip().lower()
    if session.scalar(select(User).where(User.email == email)):
        return False
    if len(password) < 12:
        raise ValueError("ADMIN_PASSWORD must be at least 12 characters")
    session.add(
        User(
            full_name="Administrator",
            email=email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
            is_active=True,
            is_verified=True,
        )
    )
    session.flush()
    return True


def main() -> None:
    from app.core.logging import configure_logging
    from app.database.session import build_session_factory, session_scope

    settings = get_settings()
    configure_logging(settings.log_level)
    with session_scope(build_session_factory(settings)) as session:
        counts = seed_reference_data(session)
        admin_created = ensure_admin(session, settings)
    logger.info("Seed complete: %s, admin_created=%s", counts, admin_created)


if __name__ == "__main__":
    main()
