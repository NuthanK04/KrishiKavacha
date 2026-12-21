"""CSV import fallback (e.g. reports downloaded from agmarknet.gov.in).

Accepts the column names AGMARKNET and data.gov.in exports use, such as
"District Name", "Market Name", "Min Price (Rs./Quintal)", "Price Date". The
unit is read from the price column header when present.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pandas as pd

from app.integrations.government.base import RawPriceRecord, map_record

_UNIT_IN_HEADER = re.compile(r"\(([^)]*(?:quintal|kg|ton)[^)]*)\)", re.IGNORECASE)


class CsvPriceSource:
    def __init__(
        self,
        path: Path,
        *,
        source: str = "AGMARKNET_CSV",
        default_unit: str = "rs/quintal",
        default_state: str | None = None,
    ) -> None:
        self.path = Path(path)
        self.name = source
        self.default_unit = default_unit
        self.default_state = default_state

    def _detect_unit(self, columns: list[str]) -> str:
        for column in columns:
            if "price" in column.lower():
                match = _UNIT_IN_HEADER.search(column)
                if match:
                    return match.group(1)
        return self.default_unit

    def fetch(self) -> Iterator[RawPriceRecord]:
        frame = pd.read_csv(self.path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        frame.columns = [str(c).strip() for c in frame.columns]
        unit = self._detect_unit(list(frame.columns))
        for row in frame.to_dict(orient="records"):
            if not any(str(v).strip() for v in row.values()):
                continue
            yield map_record(
                row, source=self.name, default_unit=unit, default_state=self.default_state
            )
