"""Indian mobile number normalization and masking."""

from __future__ import annotations

import re

_DIGITS = re.compile(r"\D")


class InvalidPhoneNumberError(ValueError):
    pass


def normalize_indian_mobile(raw: str) -> str:
    """Return +91XXXXXXXXXX for a valid Indian mobile number, else raise."""
    digits = _DIGITS.sub("", raw or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10 or digits[0] not in "6789":
        raise InvalidPhoneNumberError("Enter a valid 10-digit Indian mobile number")
    return f"+91{digits}"


def mask_phone(phone: str | None) -> str:
    if not phone:
        return ""
    return "XXXXXX" + phone[-4:]
