from __future__ import annotations

from datetime import date

from sqlalchemy import select

from app.models import AuditLog, Commodity, Market

TODAY = date.today()
AD = "/api/v1/admin"


def test_dashboard_uses_real_counts(client, admin_headers, farmer_token, add_prices) -> None:
    add_prices([{"date": TODAY, "modal": 2200}])
    add_prices([{"date": TODAY, "commodity": "Onion", "modal": 2800}], source="DEMO", is_demo=True)
    farmer_token()
    d = client.get(f"{AD}/dashboard", headers=admin_headers).json()
    assert (d["total_farmers"], d["verified_farmers"]) == (1, 1)
    assert (d["price_records"], d["demo_price_records"]) == (2, 1)
    assert d["sms_mode"] == "mock"
    assert d["sms_last_24h"]["sent"] == 1  # the OTP


def test_farmer_list_masks_phone_numbers(client, admin_headers, farmer_token) -> None:
    farmer_token()
    page = client.get(f"{AD}/farmers", headers=admin_headers).json()
    assert page["total"] == 1
    assert page["items"][0]["phone_number_masked"] == "XXXXXX3210"
    assert "9876543210" not in str(page)
    logs = client.get(f"{AD}/sms-logs", headers=admin_headers).json()
    assert logs and "9876543210" not in str(logs)


def test_ingestion_logs_and_refresh_without_key(client, admin_headers, add_prices, db) -> None:
    add_prices([{"date": TODAY, "modal": 2200}])
    logs = client.get(f"{AD}/ingestion-logs", headers=admin_headers).json()
    assert logs[0]["records_inserted"] == 1
    r = client.post(f"{AD}/refresh-prices", headers=admin_headers)
    assert r.status_code == 202 and "not configured" in r.json()["message"]
    assert db.scalar(select(AuditLog.action).where(AuditLog.action == "admin.refresh_prices"))


def test_report_review(client, admin_headers, add_prices, db) -> None:
    add_prices([{"date": TODAY, "modal": 2200}])
    market = db.scalar(select(Market.id))
    tomato = db.scalar(select(Commodity.id).where(Commodity.name == "Tomato"))
    rid = client.post(
        "/api/v1/reports",
        json={"market_id": market, "commodity_id": tomato, "offered_price_per_kg": 8},
    ).json()["id"]
    pending = client.get(f"{AD}/reports", headers=admin_headers).json()
    assert [r["id"] for r in pending] == [rid]
    r = client.patch(
        f"{AD}/reports/{rid}",
        headers=admin_headers,
        json={"review_status": "reviewed", "admin_notes": "Checked"},
    )
    assert r.json()["review_status"] == "reviewed"
    assert client.get(f"{AD}/reports", headers=admin_headers).json() == []


def test_system_health(client, admin_headers) -> None:
    h = client.get(f"{AD}/system-health", headers=admin_headers).json()
    assert h["database"]["ok"] is True
    assert h["data_freshness"]["is_stale"] is True
    assert h["government_api_key_configured"] is False


def test_admin_routes_require_auth(client) -> None:
    for path in ("dashboard", "farmers", "ingestion-logs", "sms-logs", "reports", "system-health"):
        assert client.get(f"{AD}/{path}").status_code == 401
