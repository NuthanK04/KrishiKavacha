from __future__ import annotations

import hashlib
import hmac
import json
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from app.integrations.sms.base import SendResult
from app.integrations.sms.mock_provider import MockSmsProvider
from app.models import Commodity, Market, NotificationPreference, SmsLog
from app.services.notification_service import (
    retry_failed,
    run_change_alerts,
    run_daily_alerts,
    unsubscribe_token,
)

IST = ZoneInfo("Asia/Kolkata")
TODAY = datetime.now(IST).date()


def at(hour: int, minute: int = 0, day: date = TODAY) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=IST).astimezone(UTC)


def subscribe(client, db, headers, commodity="Tomato", market="Kolar") -> None:
    cid = db.scalar(select(Commodity.id).where(Commodity.name == commodity))
    mid = db.scalar(select(Market.id).where(Market.name == market))
    assert (
        client.post(
            "/api/v1/subscriptions", headers=headers, json={"commodity_id": cid, "market_id": mid}
        ).status_code
        == 201
    )


def setup_farmer(client, db, farmer_token, *, language="en", **kw):
    tokens = farmer_token(preferred_language=language, **kw)
    subscribe(client, db, tokens["headers"])
    subscribe(client, db, tokens["headers"], commodity="Onion")
    MockSmsProvider.outbox.clear()
    return tokens


def alerts_sent(db) -> list[SmsLog]:
    return list(db.scalars(select(SmsLog).where(SmsLog.message_type == "daily_alert")))


def test_daily_alert_sent_once_with_real_date(
    client, db, db_factory, settings, add_prices, farmer_token
) -> None:
    add_prices(
        [{"date": TODAY, "modal": 2200}, {"date": TODAY, "commodity": "Onion", "modal": 2800}],
        today=TODAY,
    )
    setup_farmer(client, db, farmer_token)
    with db_factory() as s:
        result = run_daily_alerts(s, settings, now=at(7, 5))
        s.commit()
    assert result.sent == 1
    text = MockSmsProvider.outbox[-1].text
    assert "KrishiKavach - Market Update" in text
    assert f"Date: {TODAY:%d-%m-%Y}" in text
    assert "Tomato: Rs.22/kg" in text and "Onion: Rs.28/kg" in text
    assert "Source: AGMARKNET" in text and "STOP" in text
    with db_factory() as s:
        again = run_daily_alerts(s, settings, now=at(7, 10))
        s.commit()
    assert (again.sent, again.skipped_duplicate) == (0, 1)
    assert len(alerts_sent(db)) == 1


def test_not_sent_before_notification_time(
    client, db, db_factory, settings, add_prices, farmer_token
) -> None:
    add_prices([{"date": TODAY, "modal": 2200}], today=TODAY)
    setup_farmer(client, db, farmer_token)
    with db_factory() as s:
        assert run_daily_alerts(s, settings, now=at(6, 0)).not_due == 1


def test_waits_for_todays_prices_until_cutoff_then_labels_old_prices(
    client, db, db_factory, settings, add_prices, farmer_token
) -> None:
    yesterday = TODAY - timedelta(days=1)
    add_prices([{"date": yesterday, "modal": 2200}], today=TODAY)
    setup_farmer(client, db, farmer_token)
    with db_factory() as s:
        assert run_daily_alerts(s, settings, now=at(8, 0)).waiting_for_data == 1
        result = run_daily_alerts(s, settings, now=at(10, 5))
        s.commit()
    assert result.sent == 1
    text = MockSmsProvider.outbox[-1].text
    assert f"Last available: {yesterday:%d-%m-%Y}" in text
    assert f"Date: {TODAY:%d-%m-%Y}" not in text  # yesterday's price never shown as today's


def test_farmer_can_opt_out_of_old_prices(
    client, db, db_factory, settings, add_prices, farmer_token
) -> None:
    add_prices([{"date": TODAY - timedelta(days=1), "modal": 2200}], today=TODAY)
    h = setup_farmer(client, db, farmer_token)["headers"]
    client.patch("/api/v1/farmers/preferences", headers=h, json={"send_last_available": False})
    with db_factory() as s:
        assert run_daily_alerts(s, settings, now=at(12, 0)).waiting_for_data == 1


def test_kannada_alert_uses_unicode_segments(
    client, db, db_factory, settings, add_prices, farmer_token
) -> None:
    add_prices(
        [{"date": TODAY, "modal": 2200}, {"date": TODAY, "commodity": "Onion", "modal": 2800}],
        today=TODAY,
    )
    setup_farmer(client, db, farmer_token, language="kn")
    with db_factory() as s:
        run_daily_alerts(s, settings, now=at(7, 5))
        s.commit()
    text = MockSmsProvider.outbox[-1].text
    assert "ಕೃಷಿ ಕವಚ – ಮಾರುಕಟ್ಟೆ ದರ" in text and "ಟೊಮೇಟೊ: ₹22/ಕೆಜಿ" in text
    log = alerts_sent(db)[0]
    assert log.encoding == "UCS-2" and log.segments >= 2


def test_no_alert_without_consent_or_after_unsubscribe(
    client, db, db_factory, settings, add_prices, farmer_token
) -> None:
    add_prices([{"date": TODAY, "modal": 2200}], today=TODAY)
    setup_farmer(client, db, farmer_token, sms_consent=False)
    with db_factory() as s:
        assert run_daily_alerts(s, settings, now=at(7, 5)).considered == 0
    h = farmer_token("9123456789")["headers"]
    subscribe(client, db, h)
    client.post("/api/v1/notifications/unsubscribe", headers=h, json={})
    with db_factory() as s:
        assert run_daily_alerts(s, settings, now=at(7, 5)).considered == 0
    assert alerts_sent(db) == []


def test_demo_prices_are_never_sent(
    client, db, db_factory, settings, add_prices, farmer_token
) -> None:
    add_prices([{"date": TODAY, "modal": 2200}], source="DEMO", is_demo=True, today=TODAY)
    setup_farmer(client, db, farmer_token)
    with db_factory() as s:
        assert run_daily_alerts(s, settings, now=at(9, 0)).no_data == 1


def test_on_change_alert(client, db, db_factory, settings, add_prices, farmer_token) -> None:
    add_prices(
        [{"date": TODAY - timedelta(days=1), "modal": 2000}, {"date": TODAY, "modal": 2400}],
        today=TODAY,
    )
    h = setup_farmer(client, db, farmer_token)["headers"]
    client.patch(
        "/api/v1/farmers/preferences",
        headers=h,
        json={"frequency": "on_change", "price_change_threshold": 15},
    )
    with db_factory() as s:
        assert run_daily_alerts(s, settings, now=at(9, 0)).sent == 0
        assert run_change_alerts(s, settings, now=at(9, 0)).sent == 1  # +20%
        assert run_change_alerts(s, settings, now=at(9, 30)).skipped_duplicate == 1
        s.commit()


def test_failed_sms_is_retried_but_not_after_unsubscribe(
    client, db, db_factory, settings, add_prices, farmer_token
) -> None:
    add_prices([{"date": TODAY, "modal": 2200}], today=TODAY)
    h = setup_farmer(client, db, farmer_token)["headers"]
    MockSmsProvider.fail_next.append(SendResult(accepted=False, error="gateway down"))
    with db_factory() as s:
        assert run_daily_alerts(s, settings, now=at(7, 5)).failed == 1
        s.commit()
    with db_factory() as s:
        assert retry_failed(s, settings) == 1
        s.commit()
    log = alerts_sent(db)[0]
    db.refresh(log)
    assert (log.delivery_status, log.retry_count) == ("sent", 1)

    MockSmsProvider.fail_next.append(SendResult(accepted=False, error="gateway down"))
    with db_factory() as s:
        log2 = s.get(SmsLog, log.id)
        log2.delivery_status = "failed"
        s.commit()
    client.patch("/api/v1/farmers/preferences", headers=h, json={"sms_enabled": False})
    with db_factory() as s:
        assert retry_failed(s, settings) == 0


def test_delivery_webhook_is_idempotent(
    client, db, db_factory, settings, add_prices, farmer_token
) -> None:
    add_prices([{"date": TODAY, "modal": 2200}], today=TODAY)
    setup_farmer(client, db, farmer_token)
    with db_factory() as s:
        run_daily_alerts(s, settings, now=at(7, 5))
        s.commit()
    msg_id = alerts_sent(db)[0].provider_message_id
    payload = [{"provider_message_id": msg_id, "status": "delivered"}]
    assert client.post("/api/v1/webhooks/sms/delivery", json=payload).json() == {
        "received": 1,
        "updated": 1,
    }
    assert client.post("/api/v1/webhooks/sms/delivery", json=payload).json()["received"] == 0
    db.expire_all()
    log = alerts_sent(db)[0]
    assert log.delivery_status == "delivered" and log.delivered_at is not None


def test_webhook_signature_required_when_secret_set(app_factory) -> None:
    from fastapi.testclient import TestClient

    secret = "whsec-test"
    with TestClient(app_factory(sms_webhook_secret=secret)) as c:
        body = json.dumps({"message_id": "x1", "sender": "919876543210", "text": "HELP"})
        h = {"content-type": "application/json"}
        assert c.post("/api/v1/webhooks/sms/incoming", content=body, headers=h).status_code == 403
        bad = {**h, "X-Webhook-Signature": "00" * 32}
        assert c.post("/api/v1/webhooks/sms/incoming", content=body, headers=bad).status_code == 403
        sig = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
        ok = c.post(
            "/api/v1/webhooks/sms/incoming", content=body, headers={**h, "X-Webhook-Signature": sig}
        )
        assert ok.status_code == 200 and ok.json()["processed"] == 1
        token = c.post(
            "/api/v1/webhooks/sms/incoming?token=whsec-test",
            content=body.replace("x1", "x2"),
            headers=h,
        )
        assert token.status_code == 200


def inbound(client, text: str, sender: str = "919876543210", message_id: str | None = None):
    mid = message_id or f"in-{abs(hash((text, sender, datetime.now().timestamp())))}"
    return client.post(
        "/api/v1/webhooks/sms/incoming", json={"message_id": mid, "sender": sender, "text": text}
    ).json()


def test_two_way_price_and_check(client, add_prices) -> None:
    add_prices(
        [
            {"date": TODAY, "modal": 2200, "min": 1800, "max": 2600},
            {"date": TODAY, "commodity": "Green Chilli", "modal": 3200},
        ],
        today=TODAY,
    )
    reply = inbound(client, "PRICE TOMATO KOLAR")["replies"][0]
    assert reply.startswith(f"Tomato Kolar ({TODAY:%d-%m-%Y}): Rs.22/kg (min 18, max 26)")
    assert "Green Chilli Kolar" in inbound(client, "price green chilli kolar")["replies"][0]
    assert "61% below" in inbound(client, "CHECK TOMATO KOLAR 8.5")["replies"][0]
    assert "close to" in inbound(client, "CHECK TOMATO KOLAR 21")["replies"][0]
    assert "PRICE <crop>" in inbound(client, "help")["replies"][0]
    assert "Crop not recognised" in inbound(client, "PRICE XYZ KOLAR")["replies"][0]
    assert "Market not recognised" in inbound(client, "PRICE TOMATO NOWHERE")["replies"][0]
    assert "not understood" in inbound(client, "hello there")["replies"][0]


def test_two_way_kannada_alias_and_reply_language(client, add_prices) -> None:
    add_prices([{"date": TODAY, "modal": 2200}], today=TODAY)
    reply = inbound(client, "ಬೆಲೆ ಟೊಮೇಟೊ kolar", sender="919000000001")["replies"][0]
    assert "ಟೊಮೇಟೊ" in reply and "₹22/ಕೆಜಿ" in reply


def test_two_way_stale_price_is_labelled(client, add_prices) -> None:
    add_prices([{"date": TODAY - timedelta(days=2), "modal": 2200}], today=TODAY)
    reply = inbound(client, "PRICE TOMATO KOLAR")["replies"][0]
    assert "no price for today" in reply and f"{TODAY - timedelta(days=2):%d-%m-%Y}" in reply


def test_stop_and_start_by_sms(client, db, farmer_token) -> None:
    farmer_token()
    assert "unsubscribed" in inbound(client, "STOP")["replies"][0]
    pref = db.scalar(select(NotificationPreference))
    assert pref.sms_enabled is False and pref.unsubscribed_at is not None
    assert "on again" in inbound(client, "START")["replies"][0]
    db.refresh(pref)
    assert pref.can_receive_sms is True
    assert "Register" in inbound(client, "START", sender="919000000002")["replies"][0]


def test_duplicate_inbound_processed_once(client, db) -> None:
    first = inbound(client, "HELP", message_id="dup-1")
    second = inbound(client, "HELP", message_id="dup-1")
    assert (first["processed"], second["duplicates"]) == (1, 1)
    assert (
        db.scalar(
            select(func.count()).select_from(SmsLog).where(SmsLog.message_type == "command_reply")
        )
        == 1
    )


def test_inbound_rate_limit_but_stop_always_honoured(app_factory, db, farmer_token, client) -> None:
    from fastapi.testclient import TestClient

    farmer_token()
    with TestClient(app_factory(sms_inbound_rate_limit_per_hour=2)) as c:
        replies = [inbound(c, "HELP")["replies"] for _ in range(4)]
        assert replies[0] and replies[1] and not replies[3]
        assert inbound(c, "STOP")["replies"]


def test_unsubscribe_with_token(client, db, farmer_token, settings) -> None:
    farmer_token()
    r = client.post(
        "/api/v1/notifications/unsubscribe", json={"phone_number": "9876543210", "token": "bad"}
    )
    assert r.status_code == 403
    token = unsubscribe_token(settings, "+919876543210")
    r = client.post(
        "/api/v1/notifications/unsubscribe", json={"phone_number": "9876543210", "token": token}
    )
    assert r.status_code == 200
    assert db.scalar(select(NotificationPreference.sms_enabled)) is False
