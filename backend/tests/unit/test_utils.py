from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.utils.date_utils import freshness, parse_source_date
from app.utils.phone import InvalidPhoneNumberError, mask_phone, normalize_indian_mobile
from app.utils.price_converter import UnsupportedUnitError, canonical_unit, quintal_to_kg, to_per_kg
from app.utils.sms_segments import analyze


class TestPriceConversion:
    def test_quintal_to_kg_divides_by_100(self) -> None:
        assert quintal_to_kg(Decimal("2200")) == Decimal("22.0000")

    @pytest.mark.parametrize(
        ("value", "unit", "expected"),
        [
            ("2200", "Rs./Quintal", "22.0000"),
            ("22", "rs/kg", "22.0000"),
            ("22000", "Rs/Tonne", "22.0000"),
            ("1333", "rs/quintal", "13.3300"),
            ("1", "rs/quintal", "0.0100"),
        ],
    )
    def test_units(self, value: str, unit: str, expected: str) -> None:
        assert to_per_kg(Decimal(value), unit) == Decimal(expected)

    def test_none_stays_none(self) -> None:
        assert to_per_kg(None, "rs/quintal") is None

    def test_unknown_unit_rejected(self) -> None:
        with pytest.raises(UnsupportedUnitError):
            canonical_unit("Rs./100 Nos")


class TestSmsSegments:
    def test_short_english_is_one_gsm_segment(self) -> None:
        info = analyze("Tomato: Rs.22/kg")
        assert (info.encoding, info.segments) == ("GSM-7", 1)

    def test_160_gsm_chars_fit_one_segment_161_needs_two(self) -> None:
        assert analyze("a" * 160).segments == 1
        assert analyze("a" * 161).segments == 2
        assert analyze("a" * 306).segments == 2
        assert analyze("a" * 307).segments == 3

    def test_extended_chars_count_double(self) -> None:
        assert analyze("{" * 80).length == 160
        assert analyze("{" * 81).segments == 2

    def test_kannada_uses_ucs2(self) -> None:
        info = analyze("ಟೊಮೇಟೊ: ₹22/ಕೆಜಿ")
        assert info.encoding == "UCS-2"
        assert analyze("ಕ" * 70).segments == 1
        assert analyze("ಕ" * 71).segments == 2
        assert analyze("ಕ" * 134).segments == 2
        assert analyze("ಕ" * 135).segments == 3

    def test_rupee_sign_forces_ucs2(self) -> None:
        assert analyze("₹22").encoding == "UCS-2"

    def test_cost(self) -> None:
        assert analyze("a" * 200).cost(0.20) == Decimal("0.40")


class TestDates:
    @pytest.mark.parametrize("text", ["19/12/2026", "2026-12-19", "19-12-2026", "19-Dec-2026"])
    def test_source_formats(self, text: str) -> None:
        assert parse_source_date(text) == date(2026, 12, 19)

    def test_bad_date(self) -> None:
        with pytest.raises(ValueError, match="Unrecognized"):
            parse_source_date("yesterday")

    def test_freshness(self) -> None:
        today = date(2026, 12, 19)
        assert freshness(today, today, 2).label == "today"
        assert freshness(date(2026, 12, 18), today, 2).is_stale is False
        assert freshness(date(2026, 12, 17), today, 2).is_stale is True


class TestPhone:
    @pytest.mark.parametrize(
        "raw", ["9876543210", "+91 98765 43210", "919876543210", "09876543210", "98765-43210"]
    )
    def test_normalizes(self, raw: str) -> None:
        assert normalize_indian_mobile(raw) == "+919876543210"

    @pytest.mark.parametrize("raw", ["12345", "5876543210", "98765432101", "", "abcdefghij"])
    def test_rejects(self, raw: str) -> None:
        with pytest.raises(InvalidPhoneNumberError):
            normalize_indian_mobile(raw)

    def test_mask(self) -> None:
        assert mask_phone("+919876543210") == "XXXXXX3210"
