"""Source parsing, normalization, validation and the data.gov.in client (HTTP mocked)."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from app.core.exceptions import UpstreamServiceError
from app.ingestion.normalizer import RejectedRecordError, normalize
from app.ingestion.validator import validate
from app.integrations.government.base import RawPriceRecord, field_key, map_record
from app.integrations.government.csv_importer import CsvPriceSource
from app.integrations.government.data_gov import DataGovClient
from app.integrations.government.mandi_api import MandiApiClient

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
TODAY = date(2026, 12, 19)


def raw(**overrides: str) -> RawPriceRecord:
    values = dict(
        state="Karnataka",
        district="Kolar",
        market="Kolar",
        commodity="Tomato",
        variety="Local",
        grade="FAQ",
        arrival_date="19/12/2026",
        min_price="1500",
        max_price="2600",
        modal_price="2200",
        unit="rs/quintal",
        source="TEST",
    )
    values.update(overrides)
    return RawPriceRecord(**values)


class TestFieldMapping:
    @pytest.mark.parametrize(
        ("name", "key"),
        [
            ("Min_x0020_Price", "minprice"),
            ("Modal Price (Rs./Quintal)", "modalprice"),
            ("arrival_date", "arrivaldate"),
            ("Market Name", "marketname"),
        ],
    )
    def test_field_key(self, name: str, key: str) -> None:
        assert field_key(name) == key

    def test_variety_wise_api_field_names(self) -> None:
        record = map_record(
            {
                "State": "Karnataka",
                "District": "Kolar",
                "Market": "Kolar",
                "Commodity": "Tomato",
                "Variety": "Local",
                "Grade": "FAQ",
                "Arrival_Date": "19/12/2026",
                "Min_x0020_Price": "1500",
                "Max_x0020_Price": "2600",
                "Modal_x0020_Price": "2200",
            },
            source="DATA_GOV",
            default_unit="rs/quintal",
        )
        assert (record.market, record.modal_price, record.min_price) == ("Kolar", "2200", "1500")


class TestNormalizeAndValidate:
    def test_quintal_values_preserved_and_normalized(self) -> None:
        price = validate(normalize(raw()), today=TODAY)
        assert price.modal_price == Decimal("2200.00")
        assert price.modal_price_per_kg == Decimal("22.0000")
        assert price.minimum_price_per_kg == Decimal("15.0000")
        assert price.original_unit == "rs/quintal"
        assert price.normalized_unit == "rs/kg"
        assert price.price_date == TODAY

    def test_whitespace_cleaned(self) -> None:
        assert normalize(raw(market="  Kolar   APMC ")).market == "Kolar APMC"

    @pytest.mark.parametrize(
        ("override", "reason"),
        [
            ({"modal_price": ""}, "missing modal_price"),
            ({"modal_price": "abc"}, "non-numeric"),
            ({"market": ""}, "missing market"),
            ({"arrival_date": "31/02/2026"}, "Unrecognized"),
            ({"unit": "Rs./100 Nos"}, "Unsupported"),
        ],
    )
    def test_normalize_rejections(self, override: dict, reason: str) -> None:
        with pytest.raises(RejectedRecordError, match=reason):
            normalize(raw(**override))

    @pytest.mark.parametrize(
        ("override", "reason"),
        [
            ({"modal_price": "0"}, "positive"),
            ({"min_price": "3000", "max_price": "2000", "modal_price": "2500"}, "greater"),
            ({"modal_price": "5000"}, "outside"),
            ({"arrival_date": "25/12/2026"}, "future"),
            ({"modal_price": "99999999", "max_price": "99999999", "min_price": "1"}, "implausibly"),
        ],
    )
    def test_validation_rejections(self, override: dict, reason: str) -> None:
        with pytest.raises(RejectedRecordError, match=reason):
            validate(normalize(raw(**override)), today=TODAY)

    def test_zero_minimum_is_allowed(self) -> None:
        validate(normalize(raw(min_price="0")), today=TODAY)

    def test_missing_min_max_is_allowed(self) -> None:
        price = validate(normalize(raw(min_price="", max_price="")), today=TODAY)
        assert price.minimum_price is None


class TestCsvImporter:
    def test_agmarknet_export(self) -> None:
        rows = list(
            CsvPriceSource(FIXTURES / "agmarknet_sample.csv", default_state="Karnataka").fetch()
        )
        assert len(rows) == 3
        assert rows[0].district == "Kolar"
        assert rows[0].unit == "Rs./Quintal"
        assert rows[0].state == "Karnataka"
        assert normalize(rows[0]).modal_price_per_kg == Decimal("22.0000")


def _client(make_settings, handler, **kw) -> DataGovClient:
    settings = make_settings(data_gov_api_key="k", data_gov_page_size=2)
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return DataGovClient(settings, state="Karnataka", http=http, sleep=lambda _: None, **kw)


class TestDataGovClient:
    def test_requires_key(self, make_settings) -> None:
        with pytest.raises(UpstreamServiceError):
            DataGovClient(make_settings())

    def test_paginates_and_sends_filters(self, make_settings) -> None:
        payload = json.loads((FIXTURES / "data_gov_response.json").read_text())
        seen: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            params = dict(request.url.params)
            seen.append(params)
            offset = int(params["offset"])
            page = payload["records"][offset : offset + 2]
            return httpx.Response(200, json={**payload, "records": page})

        client = _client(make_settings, handler)
        records = list(client.fetch())
        assert len(records) == 3
        assert [p["offset"] for p in seen] == ["0", "2"]
        assert seen[0]["filters[state]"] == "Karnataka"
        assert seen[0]["api-key"] == "k"
        assert records[0].unit == "rs/quintal"

    def test_retries_on_429_then_succeeds(self, make_settings) -> None:
        calls = {"n": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            if calls["n"] < 3:
                return httpx.Response(429 if calls["n"] == 1 else 503, headers={"Retry-After": "1"})
            return httpx.Response(200, json={"total": 0, "records": []})

        assert list(_client(make_settings, handler).fetch()) == []
        assert calls["n"] == 3

    def test_retries_timeouts_then_gives_up(self, make_settings) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("slow", request=request)

        with pytest.raises(UpstreamServiceError, match="after retries"):
            list(_client(make_settings, handler, max_retries=2).fetch())

    def test_client_error_not_retried(self, make_settings) -> None:
        calls = {"n": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            return httpx.Response(403, json={"message": "Invalid API key"})

        with pytest.raises(UpstreamServiceError, match="403"):
            list(_client(make_settings, handler).fetch())
        assert calls["n"] == 1


class TestMandiApiClient:
    def test_fetches_latest_and_commodities_with_dedup(self, make_settings) -> None:
        row = {
            "state": "Karnataka",
            "district": "Kolar",
            "market": "Kolar APMC",
            "commodity": "Tomato",
            "variety": "Local",
            "grade": "FAQ",
            "arrival_date": "2026-12-21",
            "min_price": 1000,
            "max_price": 2000,
            "modal_price": 1500,
        }

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/v1/commodities":
                return httpx.Response(200, json={"success": True, "data": ["Tomato"]})
            return httpx.Response(200, json={"success": True, "data": [row]})

        settings = make_settings(mandi_api_enabled=True)
        http = httpx.Client(transport=httpx.MockTransport(handler))
        client = MandiApiClient(settings, state="Karnataka", commodities=["Tomato"], http=http)
        assert client.list_commodities() == ["Tomato"]
        records = list(client.fetch())
        assert len(records) == 1
        assert records[0].source == "AGMARKNET_MIRROR"
        assert records[0].market == "Kolar APMC"
        assert normalize(records[0]).modal_price_per_kg == Decimal("15.0000")

    def test_retries_503_then_succeeds(self, make_settings) -> None:
        calls = {"n": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            if calls["n"] == 1:
                return httpx.Response(503)
            return httpx.Response(200, json={"success": True, "data": []})

        settings = make_settings(mandi_api_enabled=True)
        http = httpx.Client(transport=httpx.MockTransport(handler))
        client = MandiApiClient(settings, state="Karnataka", http=http, sleep=lambda _: None)
        assert list(client.fetch()) == []
        assert calls["n"] == 2
