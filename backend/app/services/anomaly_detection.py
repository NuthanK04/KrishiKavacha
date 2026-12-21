"""Explainable, rule-based assessment of trader offers.

These rules flag *potential discrepancies* for the farmer to look into. They
never label a trader as fraudulent: a low offer can be fair for lower grades,
poor quality, small quantities or when the trader bears transport costs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

BELOW_THRESHOLD = Decimal("10")  # % below reference -> "below_reference"
UNUSUAL_THRESHOLD = Decimal("30")  # % below reference -> candidate "unusually_low"
CLOSE_BAND = Decimal("10")


@dataclass
class Assessment:
    level: str
    reasons: list[str] = field(default_factory=list)


def assess_offer(
    *,
    offer: Decimal,
    reference: Decimal | None,
    reference_min: Decimal | None,
    historical_low: Decimal | None,
    costs_per_kg: Decimal,
    reference_is_stale: bool,
    variety_matched: bool,
) -> Assessment:
    if reference is None or reference <= 0:
        return Assessment(
            "no_reference",
            ["No comparable official price was found for this market and commodity."],
        )

    pct_below = (reference - offer) / reference * 100
    reasons: list[str] = []
    if reference_is_stale:
        reasons.append("The reference price is not from today; markets may have moved.")
    if not variety_matched:
        reasons.append(
            "No price for the exact variety/grade was found; a different variety "
            "is used as the reference."
        )

    if offer >= reference:
        return Assessment(
            "above_reference", ["The offer is at or above the reported modal price.", *reasons]
        )
    if pct_below < CLOSE_BAND:
        return Assessment(
            "close_to_reference",
            [f"The offer is within {CLOSE_BAND}% of the reported modal price.", *reasons],
        )

    reasons.insert(
        0, f"The offer is {pct_below.quantize(Decimal('0.01'))}% below the reported modal price."
    )
    signals = 0
    if pct_below >= UNUSUAL_THRESHOLD:
        signals += 1
    if reference_min is not None and offer < reference_min:
        signals += 1
        reasons.append("The offer is below the lowest price reported at this market that day.")
    if historical_low is not None and offer < historical_low:
        signals += 1
        reasons.append("The offer is below the lowest modal price recorded in the last 30 days.")
    if costs_per_kg > 0 and offer + costs_per_kg >= reference:
        reasons.append(
            "After the selling costs you entered, the offer may be comparable to "
            "selling at the market yourself."
        )
        signals = 0

    if signals >= 2 and not reference_is_stale:
        reasons.append(
            "Flagged as a potential discrepancy worth checking. This is not an "
            "accusation against the trader."
        )
        return Assessment("unusually_low", reasons)
    return Assessment("below_reference", reasons)
