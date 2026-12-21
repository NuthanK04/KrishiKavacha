"""SMS encoding detection, segment counting and cost estimation.

GSM-7 messages fit 160 characters (153 per part when split). Anything outside the
GSM-7 alphabet, including Kannada, Hindi and the rupee sign, forces UCS-2, which
fits 70 UTF-16 code units (67 per part).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

_GSM_BASIC = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
_GSM_EXTENDED = set("^{}\\[~]|€\f")


@dataclass(frozen=True)
class SegmentInfo:
    encoding: str  # "GSM-7" or "UCS-2"
    length: int  # septets for GSM-7, UTF-16 code units for UCS-2
    segments: int
    per_segment: int

    def cost(self, per_segment_inr: Decimal | float) -> Decimal:
        return (Decimal(str(per_segment_inr)) * self.segments).quantize(Decimal("0.01"))


def is_gsm7(text: str) -> bool:
    return all(ch in _GSM_BASIC or ch in _GSM_EXTENDED for ch in text)


def analyze(text: str) -> SegmentInfo:
    if is_gsm7(text):
        length = sum(2 if ch in _GSM_EXTENDED else 1 for ch in text)
        single, multi, encoding = 160, 153, "GSM-7"
    else:
        length = len(text.encode("utf-16-le")) // 2
        single, multi, encoding = 70, 67, "UCS-2"
    if length <= single:
        return SegmentInfo(encoding, length, 1 if length else 0, single)
    segments = -(-length // multi)
    return SegmentInfo(encoding, length, segments, multi)
