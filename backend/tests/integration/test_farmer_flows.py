from __future__ import annotations

from datetime import date

from sqlalchemy import func, select

from app.models import Commodity, District, Market, PriceReport, SmsLog, Subscription, User

TODAY = date.today()


def _ids(db) -> tuple[int, int, int]:
    market = db.scalar(select(Market).where(Market.name == "Kolar"))
    tomato = db.scalar(select(Commodity.id).where(Commodity.name == "Tomato"))
    onion = db.scalar(select(Commodity.id).where(Commodity.name == "Onion"))
    return market.id, tomato, onion


def test_profile_update(client, farmer_token, add_prices, db) -> None:
    add_prices([{"date": TODAY, "modal": 2000}])
    district = db.scalar(select(District).where(District.name == "Kolar"))
    h = farmer_token()["headers"]
    r = client.patch(
        "/api/v1/farmers/profile",
        headers=h,
        json={"district_id": district.id, "village": "Mulbagal", "preferred_language": "hi"},
    )
    assert r.status_code == 200
    body = r.json()
    assert (
        body["district_name"],
        body["state_name"],
        body["village"],
        body["preferred_language"],
    ) == ("Kolar", "Karnataka", "Mulbagal", "hi")


def test_preferences_and_consent(client, farmer_token) -> None:
    h = farmer_token(sms_consent=False)["headers"]
    pref = client.get("/api/v1/farmers/preferences", headers=h).json()
    assert pref["sms_enabled"] is False and pref["consent_at"] is None
    pref = client.patch(
        "/api/v1/farmers/preferences",
        headers=h,
        json={
            "sms_enabled": True,
            "notification_time": "06:30:00",
            "frequency": "on_change",
            "price_change_threshold": 15,
        },
    ).json()
    assert pref["sms_enabled"] is True and pref["consent_at"] is not None
    assert (pref["notification_time"], pref["frequency"]) == ("06:30:00", "on_change")
    pref = client.patch(
        "/api/v1/farmers/preferences", headers=h, json={"sms_enabled": False}
    ).json()
    assert pref["sms_enabled"] is False and pref["unsubscribed_at"] is not None


def test_subscription_crud(client, farmer_token, add_prices, db) -> None:
    add_prices(
        [{"date": TODAY, "modal": 2000}, {"date": TODAY, "commodity": "Onion", "modal": 2800}]
    )
    market_id, tomato, onion = _ids(db)
    h = farmer_token()["headers"]
    r = client.post(
        "/api/v1/subscriptions", headers=h, json={"commodity_id": tomato, "market_id": market_id}
    )
    assert r.status_code == 201
    sub_id = r.json()["id"]
    assert r.json()["commodity_kannada_name"] == "ಟೊಮೇಟೊ"
    assert (
        client.post(
            "/api/v1/subscriptions",
            headers=h,
            json={"commodity_id": tomato, "market_id": market_id},
        ).status_code
        == 409
    )
    client.post(
        "/api/v1/subscriptions", headers=h, json={"commodity_id": onion, "market_id": market_id}
    )
    assert len(client.get("/api/v1/subscriptions", headers=h).json()) == 2
    r = client.patch(f"/api/v1/subscriptions/{sub_id}", headers=h, json={"is_active": False})
    assert r.json()["is_active"] is False
    assert client.delete(f"/api/v1/subscriptions/{sub_id}", headers=h).status_code == 204
    assert (
        client.post(
            "/api/v1/subscriptions", headers=h, json={"commodity_id": 99999, "market_id": market_id}
        ).status_code
        == 404
    )


def test_cannot_touch_other_farmers_subscription(client, farmer_token, add_prices, db) -> None:
    add_prices([{"date": TODAY, "modal": 2000}])
    market_id, tomato, _ = _ids(db)
    a = farmer_token("9876543210")["headers"]
    b = farmer_token("9123456789")["headers"]
    sub_id = client.post(
        "/api/v1/subscriptions", headers=a, json={"commodity_id": tomato, "market_id": market_id}
    ).json()["id"]
    assert client.delete(f"/api/v1/subscriptions/{sub_id}", headers=b).status_code == 404


def test_reports_anonymous_by_default(client, farmer_token, add_prices, db) -> None:
    add_prices([{"date": TODAY, "modal": 2200}])
    market_id, tomato, _ = _ids(db)
    h = farmer_token()["headers"]
    r = client.post(
        "/api/v1/reports",
        headers=h,
        json={
            "market_id": market_id,
            "commodity_id": tomato,
            "offered_price_per_kg": 8,
            "description": "Offer much lower than market",
        },
    )
    assert r.status_code == 201
    assert r.json()["reference_price"] == 22.0
    assert db.scalar(select(PriceReport.farmer_id)) is None
    assert client.get("/api/v1/reports/me", headers=h).json() == []
    client.post(
        "/api/v1/reports",
        headers=h,
        json={
            "market_id": market_id,
            "commodity_id": tomato,
            "offered_price_per_kg": 8,
            "anonymous": False,
        },
    )
    assert len(client.get("/api/v1/reports/me", headers=h).json()) == 1
    # Public visitors can report too.
    assert (
        client.post(
            "/api/v1/reports",
            json={"market_id": market_id, "commodity_id": tomato, "offered_price_per_kg": 9},
        ).status_code
        == 201
    )


def test_account_deletion_scrubs_personal_data(client, farmer_token, add_prices, db) -> None:
    add_prices([{"date": TODAY, "modal": 2200}])
    market_id, tomato, _ = _ids(db)
    h = farmer_token()["headers"]
    client.post(
        "/api/v1/subscriptions", headers=h, json={"commodity_id": tomato, "market_id": market_id}
    )
    assert client.delete("/api/v1/farmers/account", headers=h).status_code == 204
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(User).where(User.role == "farmer")) == 0
    assert db.scalar(select(func.count()).select_from(Subscription)) == 0
    phones = set(db.scalars(select(SmsLog.phone_number)))
    assert phones == {"deleted"}
    assert client.get("/api/v1/auth/me", headers=h).status_code == 401
