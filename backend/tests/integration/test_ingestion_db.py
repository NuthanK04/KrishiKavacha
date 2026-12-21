from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select

from app.ingestion.collector import collect_data_gov, import_csv
from app.models import Commodity, District, IngestionLog, Market, MarketPrice

TODAY = date.today()


def test_insert_then_rerun_is_duplicate_safe(add_prices, db) -> None:
    rows = [
        {"date": TODAY, "modal": 2200, "min": 1500, "max": 2600},
        {"date": TODAY, "commodity": "Onion", "modal": 2800, "min": 2000, "max": 3000},
    ]
    first = add_prices(rows)
    assert (first.records_inserted, first.records_updated) == (2, 0)
    second = add_prices(rows)
    assert (second.records_inserted, second.records_updated) == (0, 0)
    assert second.details["unchanged"] == 2
    assert db.scalar(select(func.count()).select_from(MarketPrice)) == 2


def test_source_correction_updates_existing_row(add_prices, db) -> None:
    add_prices([{"date": TODAY, "modal": 2200, "min": 1500, "max": 2600}])
    log = add_prices([{"date": TODAY, "modal": 2400, "min": 1500, "max": 2600}])
    assert (log.records_inserted, log.records_updated) == (0, 1)
    price = db.scalar(select(MarketPrice))
    assert price.modal_price == Decimal("2400.00")
    assert price.modal_price_per_kg == Decimal("24.0000")


def test_duplicates_within_one_batch_keep_last(add_prices, db) -> None:
    log = add_prices([{"date": TODAY, "modal": 2000}, {"date": TODAY, "modal": 2100}])
    assert log.records_inserted == 1
    assert db.scalar(select(MarketPrice.modal_price)) == Decimal("2100.00")


def test_history_is_kept_per_date(add_prices, db) -> None:
    add_prices([{"date": TODAY - timedelta(days=d), "modal": 2000 + d} for d in range(5)])
    assert db.scalar(select(func.count()).select_from(MarketPrice)) == 5


def test_rejected_records_are_counted_with_reasons(add_prices) -> None:
    log = add_prices(
        [
            {"date": TODAY, "modal": 2200},
            {"date": TODAY, "commodity": "Onion", "modal": 0},
            {"date": TODAY + timedelta(days=5), "commodity": "Potato", "modal": 1800},
        ]
    )
    assert log.status == "partial"
    assert (log.records_inserted, log.records_rejected) == (1, 2)
    assert set(log.details["rejection_reasons"]) == {
        "modal_price must be positive",
        "price_date is in the future",
    }


def test_markets_districts_and_new_commodities_created_from_source(add_prices, db) -> None:
    add_prices(
        [
            {
                "date": TODAY,
                "district": "Mysore",
                "market": "Mysore (Bandipalya)",
                "commodity": "Cucumbar(Kheera)",
                "modal": 1200,
            },
            {"date": TODAY, "commodity": "Dragon Fruit", "modal": 9000},
        ]
    )
    assert db.scalar(select(Market.name).where(Market.name == "Mysore (Bandipalya)"))
    assert db.scalar(select(District.name).where(District.name == "Mysore"))
    # AGMARKNET spelling maps onto the seeded commodity instead of creating a new one.
    assert (
        db.scalar(select(func.count()).select_from(Commodity).where(Commodity.name.like("Cucumb%")))
        == 1
    )
    # Unknown commodities extend the list.
    assert db.scalar(select(Commodity.category).where(Commodity.name == "Dragon Fruit")) == "other"


def test_csv_import(db, settings) -> None:
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "agmarknet_sample.csv"
    log = import_csv(db, settings, fixture, default_state="Karnataka")
    db.commit()
    # Fixture rows are dated 19-Dec-2026, so whether they are "future" depends on today.
    assert log.records_fetched == 3
    assert log.records_inserted + log.records_rejected == 3


def test_missing_api_key_logs_failure(db, settings) -> None:
    logs = collect_data_gov(db, settings, trigger="manual")
    assert logs[0].status == "failed"
    assert "DATA_GOV_API_KEY" in logs[0].error_message
    assert db.scalar(select(func.count()).select_from(IngestionLog)) == 1
