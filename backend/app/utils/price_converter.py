"""Price unit normalization.

Official sources usually report rupees per quintal (100 kg), but not always.
Each supported unit maps to how many kilograms it covers; anything else is
rejected rather than guessed.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal

KG_PER_UNIT: dict[str, Decimal] = {
    "rs/quintal": Decimal("100"),
    "rs/kg": Decimal("1"),
    "rs/tonne": Decimal("1000"),
    "rs/10kg": Decimal("10"),
}

NORMALIZED_UNIT = "rs/kg"

_ALIASES = {
    "rs./quintal": "rs/quintal",
    "rs/qtl": "rs/quintal",
    "rs/qntl": "rs/quintal",
    "rs per quintal": "rs/quintal",
    "quintal": "rs/quintal",
    "rs./kg": "rs/kg",
    "rs per kg": "rs/kg",
    "kg": "rs/kg",
    "rs/ton": "rs/tonne",
    "rs/mt": "rs/tonne",
    "rs./10 kg": "rs/10kg",
    "rs/10 kg": "rs/10kg",
}


class UnsupportedUnitError(ValueError):
    pass


def canonical_unit(raw: str) -> str:
    key = re.sub(r"\s+", " ", raw.strip().lower().replace("₹", "rs"))
    key = _ALIASES.get(key, key)
    if key not in KG_PER_UNIT:
        raise UnsupportedUnitError(f"Unsupported price unit: {raw!r}")
    return key


def to_per_kg(value: Decimal | None, unit: str) -> Decimal | None:
    """Convert a price in ``unit`` to rupees per kg, rounded to 4 decimal places."""
    if value is None:
        return None
    factor = KG_PER_UNIT[canonical_unit(unit)]
    return (Decimal(value) / factor).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def quintal_to_kg(value: Decimal) -> Decimal:
    return to_per_kg(value, "rs/quintal")  # type: ignore[return-value]


def money(value: Decimal | float | int) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
