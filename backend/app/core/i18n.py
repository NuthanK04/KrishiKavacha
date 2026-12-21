"""Server-side message catalogue for SMS and voice replies (en, kn, hi)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

LOCALES_DIR = Path(__file__).resolve().parents[1] / "locales"
SUPPORTED_LANGUAGES = ("en", "kn", "hi")


@lru_cache
def _catalogue(language: str) -> dict[str, str]:
    path = LOCALES_DIR / f"{language}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def t(language: str, key: str, **values: object) -> str:
    lang = language if language in SUPPORTED_LANGUAGES else "en"
    template = _catalogue(lang).get(key) or _catalogue("en")[key]
    return template.format(**values)


def detect_language(text: str) -> str:
    """Guess the language of free text from its script."""
    for ch in text:
        if "\u0c80" <= ch <= "\u0cff":
            return "kn"
        if "\u0900" <= ch <= "\u097f":
            return "hi"
    return "en"
