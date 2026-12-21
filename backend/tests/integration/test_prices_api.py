from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select

from app.models import Commodity, Market

TODAY = date.today()
P = "/api/v1/prices"


def test_latest_returns_newest_per_market_with_trend(client, add_prices, db) -> None:
    add_prices(
        [
            {"date": TODAY - timedelta(days=1), "modal": 2000, "min": 1500, "max": 2500},
            {"date": TODAY, "modal": 2200, "min": 1500, "max": 2600},
            {"date": TODAY, "market": "Bangalore", "district": "Bangalore", "modal": 2600},
        ]
    )
    body = client.get(f"{P}/latest", params={"commodity_id": 1}).json()
    assert body["total"] == 2
    kolar = next(i for i in body["items"] if i["market_name"] == "Kolar")
    assert kolar["modal_price"] == 2200.0
    assert kolar["original_unit"] == "rs/quintal"
    assert kolar["modal_price_per_kg"] == 22.0
    assert kolar["previous_modal_price_per_kg"] == 20.0
    assert kolar["change_percent"] == 10.0 and kolar["trend"] == "up"
    assert kolar["freshness"] == {
        "age_days": 0,
        "is_today": True,
        "is_stale": False,
        "label": "today",
    }
    assert kolar["source"] == "TEST" and kolar["is_demo"] is False
    assert "not guaranteed" in body["disclaimer"]


def test_stale_prices_are_flagged_not_hidden(client, add_prices) -> None:
    add_prices([{"date": TODAY - timedelta(days=4), "modal": 2000}])
    item = client.get(f"{P}/latest").json()["items"][0]
    assert item["price_date"] == (TODAY - timedelta(days=4)).isoformat()
    assert item["freshness"]["is_stale"] is True
    assert item["freshness"]["label"] == "4 days old"


def test_demo_data_is_labelled_and_can_be_excluded(client, add_prices) -> None:
    add_prices([{"date": TODAY, "modal": 2000}], source="DEMO", is_demo=True)
    assert client.get(f"{P}/latest").json()["items"][0]["is_demo"] is True
    assert client.get(f"{P}/latest", params={"include_demo": False}).json()["total"] == 0


def test_official_price_preferred_over_demo(client, add_prices) -> None:
    add_prices([{"date": TODAY, "modal": 9900}], source="DEMO", is_demo=True)
    add_prices([{"date": TODAY - timedelta(days=1), "modal": 2000}])
    items = client.get(f"{P}/latest").json()["items"]
    assert [i["is_demo"] for i in items] == [False]


def test_search_by_kannada_alias_and_market(client, add_prices) -> None:
    add_prices(
        [{"date": TODAY, "modal": 2000}, {"date": TODAY, "commodity": "Onion", "modal": 2800}]
    )
    assert client.get(f"{P}/latest", params={"q": "ಟೊಮೇಟೊ"}).json()["total"] == 1
    assert client.get(f"{P}/latest", params={"q": "kola"}).json()["total"] == 2
    assert client.get(f"{P}/latest", params={"q": "zzz"}).json()["total"] == 0


def test_filters_sort_and_pagination(client, add_prices) -> None:
    add_prices(
        [
            {"date": TODAY, "commodity": c, "modal": m}
            for c, m in [("Tomato", 2000), ("Onion", 2800), ("Potato", 1500)]
        ]
    )
    body = client.get(f"{P}/latest", params={"sort": "price_desc", "page_size": 2}).json()
    assert [i["commodity_name"] for i in body["items"]] == ["Onion", "Tomato"]
    assert body["total"] == 3
    page2 = client.get(
        f"{P}/latest", params={"sort": "price_desc", "page_size": 2, "page": 2}
    ).json()
    assert [i["commodity_name"] for i in page2["items"]] == ["Potato"]
    veg = client.get(f"{P}/latest", params={"category": "vegetable"}).json()
    assert veg["total"] == 3


def test_history_does_not_invent_missing_days(client, add_prices, db) -> None:
    add_prices([{"date": TODAY - timedelta(days=d), "modal": 2000 + d * 10} for d in (0, 1, 5)])
    market = db.scalar(select(Market.id))
    body = client.get(f"{P}/history", params={"market_id": market, "commodity_id": 1}).json()
    assert len(body["series"][0]["points"]) == 3


def test_trends(client, add_prices, db) -> None:
    add_prices(
        [{"date": TODAY - timedelta(days=d), "modal": 2000 + (10 - d) * 50} for d in range(10)]
    )
    market = db.scalar(select(Market.id))
    t = client.get(
        f"{P}/trends", params={"market_id": market, "commodity_id": 1, "days": 30}
    ).json()
    assert t["observations"] == 10 and t["missing_days"] == 20
    assert t["first_price"] == 20.5 and t["last_price"] == 25.0
    assert t["change_percent"] == 21.95
    assert t["volatility_percent"] is not None
    assert t["seasonal_monthly"]


def test_compare_sorted_by_price(client, add_prices, db) -> None:
    add_prices(
        [
            {"date": TODAY, "modal": 2000},
            {"date": TODAY, "market": "Bangalore", "district": "Bangalore", "modal": 2600},
        ]
    )
    tomato = db.scalar(select(Commodity.id).where(Commodity.name == "Tomato"))
    items = client.get(f"{P}/compare", params={"commodity_id": tomato}).json()["items"]
    assert [i["market_name"] for i in items] == ["Bangalore", "Kolar"]


def test_summary_and_locations(client, add_prices) -> None:
    add_prices([{"date": TODAY, "modal": 2000}])
    s = client.get(f"{P}/summary").json()
    assert (s["markets_with_data"], s["official_records"], s["is_stale"]) == (1, 1, False)
    states = client.get("/api/v1/states").json()
    assert states[0]["name"] == "Karnataka"
    districts = client.get("/api/v1/districts", params={"state_id": states[0]["id"]}).json()
    assert [d["name"] for d in districts] == ["Kolar"]
    markets = client.get("/api/v1/markets", params={"with_prices": True}).json()
    assert markets[0]["state_name"] == "Karnataka"
    assert client.get("/api/v1/markets/9999").status_code == 404
    commodity = client.get("/api/v1/commodities/1").json()
    assert "ಟೊಮೇಟೊ" in commodity["aliases"]
    assert len(client.get("/api/v1/commodities", params={"category": "fruit"}).json()) == 8
