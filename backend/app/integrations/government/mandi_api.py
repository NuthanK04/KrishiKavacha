"""Keyless fallback client for live AGMARKNET mandi prices via mandi-api.onrender.com.

Used only when DATA_GOV_API_KEY is not configured and MANDI_API_ENABLED=true.
Records are tagged source='AGMARKNET_MIRROR' so provenance stays transparent and
distinct from direct api.data.gov.in ('DATA_GOV') and synthetic 'DEMO' rows.
"""

from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable, Iterable, Iterator
from typing import Any

import httpx

from app.core.config import Settings
from app.core.exceptions import UpstreamServiceError
from app.integrations.government.base import RawPriceRecord, map_record

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class MandiApiClient:
    name = "AGMARKNET_MIRROR"

    def __init__(
        self,
        settings: Settings,
        *,
        state: str = "Karnataka",
        commodities: Iterable[str] | None = None,
        unit: str = "rs/quintal",
        http: httpx.Client | None = None,
        max_retries: int = 3,
        backoff_base: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.settings = settings
        self.state = state
        self.commodities = list(commodities) if commodities is not None else None
        self.unit = unit
        self.http = http or httpx.Client(timeout=settings.mandi_api_timeout_seconds)
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.sleep = sleep
        self.requests_made = 0

    def _get_json(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self.settings.mandi_api_base_url}{path}"
        last_error = ""
        for attempt in range(self.max_retries + 1):
            try:
                response = self.http.get(url, params=params)
                self.requests_made += 1
            except httpx.TimeoutException as exc:
                last_error = f"timeout: {exc}"
            except httpx.TransportError as exc:
                last_error = f"transport error: {type(exc).__name__}"
            else:
                if response.status_code == 200:
                    try:
                        payload = response.json()
                    except ValueError as exc:
                        raise UpstreamServiceError("mandi-api returned non-JSON") from exc
                    if isinstance(payload, dict) and payload.get("success") is False:
                        raise UpstreamServiceError(
                            "mandi-api returned error", details=payload.get("message")
                        )
                    return payload
                if response.status_code not in RETRYABLE_STATUS:
                    raise UpstreamServiceError(
                        f"mandi-api returned HTTP {response.status_code}",
                        details=response.text[:300],
                    )
                last_error = f"HTTP {response.status_code}"
            if attempt < self.max_retries:
                delay = self.backoff_base * (2**attempt) + random.uniform(0, 0.5)  # noqa: S311
                logger.warning("mandi-api %s on %s, retrying in %.1fs", last_error, path, delay)
                self.sleep(delay)
        raise UpstreamServiceError(f"mandi-api failed after retries: {last_error}")

    def list_commodities(self) -> list[str]:
        payload = self._get_json("/v1/commodities", params={"state": self.state})
        items = payload.get("data") or []
        return [str(item).strip() for item in items if str(item).strip()]

    def fetch(self) -> Iterator[RawPriceRecord]:
        seen: set[str] = set()

        def emit_rows(rows: list[dict[str, Any]]) -> Iterator[RawPriceRecord]:
            for row in rows:
                record = map_record(
                    row,
                    source=self.name,
                    default_unit=self.unit,
                    default_state=self.state,
                )
                key = record.source_record_identifier or ""
                if key and key in seen:
                    continue
                if key:
                    seen.add(key)
                yield record

        # 1. Latest snapshot across the state (covers all recently traded markets & crops).
        latest_payload = self._get_json("/v1/prices", params={"state": self.state})
        yield from emit_rows(latest_payload.get("data") or [])

        # 2. Recent multi-day market-level records for each requested commodity.
        target_commodities = self.commodities or []
        for commodity in target_commodities:
            try:
                payload = self._get_json(
                    "/v1/prices",
                    params={"state": self.state, "commodity": commodity},
                )
            except UpstreamServiceError as exc:
                logger.warning(
                    "Skipping commodity %r for state %r from mandi-api: %s",
                    commodity,
                    self.state,
                    exc.message,
                )
                continue
            yield from emit_rows(payload.get("data") or [])
