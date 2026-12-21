"""Client for the Open Government Data Platform (api.data.gov.in) resource API.

Handles pagination (limit/offset), filters, timeouts, retries with exponential
backoff and Retry-After for 429/5xx, and tolerant field-name mapping. The unit
is not returned by the API; AGMARKNET mandi prices are documented in rupees per
quintal, which is the default here and can be overridden per resource.
"""

from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable, Iterator
from typing import Any

import httpx

from app.core.config import Settings
from app.core.exceptions import UpstreamServiceError
from app.integrations.government.base import RawPriceRecord, map_record

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class DataGovClient:
    name = "DATA_GOV"

    def __init__(
        self,
        settings: Settings,
        *,
        state: str | None = None,
        commodity: str | None = None,
        arrival_date: str | None = None,
        resource_id: str | None = None,
        unit: str = "rs/quintal",
        http: httpx.Client | None = None,
        max_retries: int = 4,
        backoff_base: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not settings.data_gov_configured:
            raise UpstreamServiceError("DATA_GOV_API_KEY is not configured")
        self.settings = settings
        self.state = state
        self.commodity = commodity
        self.arrival_date = arrival_date
        self.resource_id = resource_id or settings.data_gov_resource_id
        self.unit = unit
        self.http = http or httpx.Client(timeout=settings.data_gov_timeout_seconds)
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.sleep = sleep
        self.pages_fetched = 0
        self.total_reported: int | None = None

    @property
    def url(self) -> str:
        return f"{self.settings.data_gov_base_url}/resource/{self.resource_id}"

    def _params(self, offset: int) -> dict[str, Any]:
        params: dict[str, Any] = {
            "api-key": self.settings.data_gov_api_key.get_secret_value(),
            "format": "json",
            "limit": self.settings.data_gov_page_size,
            "offset": offset,
        }
        if self.state:
            params["filters[state]"] = self.state
        if self.commodity:
            params["filters[commodity]"] = self.commodity
        if self.arrival_date:
            params["filters[arrival_date]"] = self.arrival_date
        return params

    def _get_page(self, offset: int) -> dict[str, Any]:
        last_error = ""
        for attempt in range(self.max_retries + 1):
            try:
                response = self.http.get(self.url, params=self._params(offset))
            except httpx.TimeoutException as exc:
                last_error = f"timeout: {exc}"
            except httpx.TransportError as exc:
                last_error = f"transport error: {type(exc).__name__}"
            else:
                if response.status_code == 200:
                    try:
                        return response.json()
                    except ValueError as exc:
                        raise UpstreamServiceError("data.gov.in returned non-JSON") from exc
                if response.status_code not in RETRYABLE_STATUS:
                    raise UpstreamServiceError(
                        f"data.gov.in returned HTTP {response.status_code}",
                        details=response.text[:300],
                    )
                last_error = f"HTTP {response.status_code}"
                retry_after = response.headers.get("Retry-After")
                if retry_after and retry_after.isdigit() and attempt < self.max_retries:
                    self.sleep(min(float(retry_after), 60.0))
                    continue
            if attempt < self.max_retries:
                delay = self.backoff_base * (2**attempt) + random.uniform(0, 0.5)  # noqa: S311
                logger.warning("data.gov.in %s, retrying in %.1fs", last_error, delay)
                self.sleep(delay)
        raise UpstreamServiceError(f"data.gov.in failed after retries: {last_error}")

    def fetch(self) -> Iterator[RawPriceRecord]:
        offset = 0
        page_size = self.settings.data_gov_page_size
        for _ in range(self.settings.data_gov_max_pages):
            data = self._get_page(offset)
            self.pages_fetched += 1
            if data.get("status") == "error":
                raise UpstreamServiceError("data.gov.in error", details=data.get("message"))
            records = data.get("records") or []
            total = data.get("total")
            if isinstance(total, int | str) and str(total).isdigit():
                self.total_reported = int(total)
            for row in records:
                yield map_record(
                    row, source=self.name, default_unit=self.unit, default_state=self.state
                )
            offset += len(records)
            if len(records) < page_size:
                return
            if self.total_reported is not None and offset >= self.total_reported:
                return
        logger.warning("data.gov.in pagination stopped at max pages (%s)", self.pages_fetched)
