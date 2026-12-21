from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select

from app.models import Market, TraderOfferCheck

TODAY = date.today()
I = "/api/v1/intelligence"


def _market(db, name: str = "Kolar") -> int:
    return db.scalar(select(Market.id).where(Market.name == name))


def test_brief_example_tomato_offer(client, add_prices, db) -> None:
    """Modal Rs.22/kg, offer Rs.8/kg, 500 kg -> Rs.14/kg, 63.64%, Rs.7,000 gross difference."""
    add_prices(
        [{"date": TODAY, "modal": 2200, "min": 1800, "max": 2600}]
        + [{"date": TODAY - timedelta(days=d), "modal": 2100} for d in range(1, 8)]
    )
    r = client.post(
        f"{I}/verify-offer",
        json={
            "commodity_id": 1,
            "market_id": _market(db),
            "quantity_kg": 500,
            "offered_price_per_kg": 8,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["reference"]["modal_price_per_kg"] == 22.0
    assert body["price_difference_per_kg"] == 14.0
    assert body["percentage_below_reference"] == 63.64
    assert body["gross_revenue_at_offer"] == 4000.0
    assert body["gross_revenue_at_reference"] == 11000.0
    assert body["gross_revenue_difference"] == 7000.0
    assert body["assessment"] == "unusually_low"
    assert "not a guaranteed selling price" in body["disclaimer"]
    assert db.scalar(select(TraderOfferCheck.assessment)) == "unusually_low"


def test_costs_reduce_net_difference(client, add_prices, db) -> None:
    add_prices([{"date": TODAY, "modal": 2200}])
    body = client.post(
        f"{I}/verify-offer",
        json={
            "commodity_id": 1,
            "market_id": _market(db),
            "quantity_kg": 500,
            "offered_price_per_kg": 8,
            "transportation_cost": 1000,
            "commission_percent": 10,
            "market_fees": 100,
            "other_costs": 50,
            "save": False,
        },
    ).json()
    # 11000 - (1000 + 1100 + 100 + 50) = 8750 at market; minus 4000 at offer = 4750
    assert body["total_selling_costs"] == 2250.0
    assert body["estimated_net_at_market"] == 8750.0
    assert body["estimated_net_difference"] == 4750.0
    assert body["check_id"] is None


def test_no_reference_price(client, add_prices, db) -> None:
    add_prices([{"date": TODAY - timedelta(days=30), "modal": 2200}])
    body = client.post(
        f"{I}/verify-offer",
        json={
            "commodity_id": 1,
            "market_id": _market(db),
            "quantity_kg": 100,
            "offered_price_per_kg": 8,
        },
    ).json()
    assert body["assessment"] == "no_reference" and body["reference"] is None


def test_variety_matching(client, add_prices, db) -> None:
    add_prices(
        [
            {"date": TODAY, "modal": 2200, "variety": "Hybrid"},
            {"date": TODAY, "modal": 1500, "variety": "Local"},
        ]
    )
    body = client.post(
        f"{I}/verify-offer",
        json={
            "commodity_id": 1,
            "market_id": _market(db),
            "quantity_kg": 100,
            "offered_price_per_kg": 14,
            "variety": "local",
        },
    ).json()
    assert body["reference"]["variety"] == "Local"
    assert body["reference"]["matched_on"] == ["variety"]
    assert body["assessment"] == "close_to_reference"


def test_net_earnings(client) -> None:
    body = client.post(
        f"{I}/net-earnings",
        json={
            "quantity_kg": 500,
            "price_per_kg": 22,
            "transportation_cost": 800,
            "commission_percent": 4,
            "market_fees": 110,
        },
    ).json()
    assert body == {
        **body,
        "gross_revenue": 11000.0,
        "commission": 440.0,
        "total_costs": 1350.0,
        "net_earnings": 9650.0,
        "net_per_kg": 19.3,
    }


def test_best_market_ranks_by_net_not_price(client, add_prices, db) -> None:
    add_prices(
        [
            {"date": TODAY, "modal": 2000},
            {"date": TODAY, "market": "Bangalore", "district": "Bangalore", "modal": 2400},
        ]
    )
    kolar, blr = _market(db), _market(db, "Bangalore")
    body = client.post(
        f"{I}/best-market",
        json={
            "commodity_id": 1,
            "quantity_kg": 1000,
            "candidates": [
                {"market_id": kolar, "transportation_cost": 500},
                {"market_id": blr, "transportation_cost": 3000, "commission_percent": 5},
            ],
        },
    ).json()
    # Kolar: 20000 - 500 = 19500. Bangalore: 24000 - 3000 - 1200 = 19800.
    assert [o["market_name"] for o in body["options"]] == ["Bangalore", "Kolar"]
    assert body["options"][0]["estimated_net_earnings"] == 19800.0
    assert body["options"][1]["estimated_net_earnings"] == 19500.0
    assert body["options"][0]["distance_km"] is None
    # Higher transport flips the ranking even though Bangalore's price is higher.
    body = client.post(
        f"{I}/best-market",
        json={
            "commodity_id": 1,
            "quantity_kg": 1000,
            "candidates": [
                {"market_id": kolar, "transportation_cost": 500},
                {"market_id": blr, "transportation_cost": 4000, "commission_percent": 5},
            ],
        },
    ).json()
    assert body["options"][0]["market_name"] == "Kolar"


def test_best_market_without_candidates_and_missing_data(client, add_prices, db) -> None:
    add_prices([{"date": TODAY, "modal": 2000}])
    body = client.post(f"{I}/best-market", json={"commodity_id": 1, "quantity_kg": 100}).json()
    assert len(body["options"]) == 1 and body["options"][0]["costs_provided"] is False
    assert "Enter transport" in body["recommendation"]
    body = client.post(
        f"{I}/best-market",
        json={"commodity_id": 1, "quantity_kg": 100, "candidates": [{"market_id": 9999}]},
    ).json()
    assert body["options"] == [] and body["unavailable_market_ids"] == [9999]


def test_anomalies_hide_small_groups(client, add_prices, db) -> None:
    add_prices(
        [{"date": TODAY, "modal": 2200, "min": 1800}]
        + [{"date": TODAY - timedelta(days=d), "modal": 2100} for d in range(1, 8)]
    )
    for _ in range(2):
        client.post(
            f"{I}/verify-offer",
            json={
                "commodity_id": 1,
                "market_id": _market(db),
                "quantity_kg": 100,
                "offered_price_per_kg": 8,
            },
        )
    assert client.get(f"{I}/anomalies").json()["offer_groups"] == []  # default min_checks=3
    groups = client.get(f"{I}/anomalies", params={"min_checks": 2}).json()["offer_groups"]
    assert groups[0]["unusually_low_checks"] == 2


def test_forecasts_empty_until_generated(client) -> None:
    body = client.get(f"{I}/forecasts").json()
    assert body["items"] == [] and "not official" in body["note"]


def test_voice_query_grounded_in_db(client, add_prices) -> None:
    add_prices([{"date": TODAY, "modal": 2200, "min": 1800, "max": 2600}])
    r = client.post(
        "/api/v1/voice/query", json={"text": "ಇವತ್ತು ಕೋಲಾರ ಮಾರುಕಟ್ಟೆಯಲ್ಲಿ ಟೊಮೇಟೊ ಬೆಲೆ ಎಷ್ಟು?"}
    ).json()
    assert r["grounded"] is True and r["language"] == "kn"
    assert "₹22" in r["answer"] and "ಟೊಮೇಟೊ" in r["answer"]
    r = client.post("/api/v1/voice/query", json={"text": "price of onion in kolar"}).json()
    assert r["grounded"] is False  # no onion data: says so instead of guessing
