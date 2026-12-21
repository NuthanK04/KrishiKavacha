from __future__ import annotations

from decimal import Decimal as D

from app.services.anomaly_detection import assess_offer


def assess(offer, ref="22", ref_min="15", hist_low="18", costs="0", stale=False, matched=True):
    return assess_offer(
        offer=D(offer),
        reference=D(ref) if ref else None,
        reference_min=D(ref_min) if ref_min else None,
        historical_low=D(hist_low) if hist_low else None,
        costs_per_kg=D(costs),
        reference_is_stale=stale,
        variety_matched=matched,
    )


def test_no_reference() -> None:
    assert assess("8", ref=None).level == "no_reference"


def test_above_and_close() -> None:
    assert assess("23").level == "above_reference"
    assert assess("21").level == "close_to_reference"


def test_brief_example_is_unusually_low_but_not_an_accusation() -> None:
    result = assess("8")
    assert result.level == "unusually_low"
    assert any("63.64%" in r for r in result.reasons)
    assert any("not an accusation" in r for r in result.reasons)
    assert not any("fraud" in r.lower() for r in result.reasons)


def test_moderately_low_is_only_below_reference() -> None:
    assert assess("17", hist_low="16").level == "below_reference"


def test_stale_reference_is_never_flagged_unusual() -> None:
    result = assess("8", stale=True)
    assert result.level == "below_reference"
    assert any("not from today" in r for r in result.reasons)


def test_selling_costs_can_explain_low_offer() -> None:
    result = assess("8", costs="15")
    assert result.level == "below_reference"
    assert any("comparable" in r for r in result.reasons)


def test_variety_mismatch_is_disclosed() -> None:
    assert any("different variety" in r for r in assess("21", matched=False).reasons)
