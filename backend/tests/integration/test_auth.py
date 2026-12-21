from __future__ import annotations

from sqlalchemy import select

from app.integrations.sms.mock_provider import MockSmsProvider
from app.models import OtpChallenge, SmsLog, User

A = "/api/v1/auth"


def test_register_sends_otp_and_stores_only_a_hash(client, db) -> None:
    r = client.post(
        f"{A}/register",
        json={
            "phone_number": "98765 43210",
            "full_name": "Asha",
            "preferred_language": "kn",
            "sms_consent": True,
        },
    )
    assert r.status_code == 201
    otp = r.json()["debug_otp"]
    assert r.json()["message"].endswith("XXXXXX3210")
    challenge = db.scalar(select(OtpChallenge))
    assert challenge.phone_number == "+919876543210"
    assert otp not in challenge.code_hash
    log = db.scalar(select(SmsLog).where(SmsLog.message_type == "otp"))
    assert otp not in log.message and "redacted" in log.message
    assert MockSmsProvider.outbox[-1].text.startswith(otp)  # Kannada template, code first
    assert MockSmsProvider.outbox[-1].language == "kn"


def test_full_otp_login(client, farmer_token) -> None:
    tokens = farmer_token()
    me = client.get(f"{A}/me", headers=tokens["headers"]).json()
    assert me["role"] == "farmer" and me["is_verified"] is True
    assert me["phone_number_masked"] == "XXXXXX3210"


def test_registering_verified_number_conflicts(client, farmer_token) -> None:
    farmer_token()
    r = client.post(f"{A}/register", json={"phone_number": "9876543210", "full_name": "X"})
    assert r.status_code == 409


def test_invalid_phone_rejected(client) -> None:
    r = client.post(f"{A}/request-otp", json={"phone_number": "12345"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


def test_wrong_otp_attempt_limit(client) -> None:
    client.post(f"{A}/request-otp", json={"phone_number": "9876543210"})
    for _ in range(5):
        r = client.post(f"{A}/verify-otp", json={"phone_number": "9876543210", "code": "000000"})
        assert r.status_code == 401
    r = client.post(f"{A}/verify-otp", json={"phone_number": "9876543210", "code": "000000"})
    assert "Too many" in r.json()["error"]["message"]


def test_otp_is_single_use_and_new_request_invalidates_old(client) -> None:
    old = client.post(f"{A}/request-otp", json={"phone_number": "9876543210"}).json()["debug_otp"]
    new = client.post(f"{A}/request-otp", json={"phone_number": "9876543210"}).json()["debug_otp"]
    if old != new:
        r = client.post(f"{A}/verify-otp", json={"phone_number": "9876543210", "code": old})
        assert r.status_code == 401
    ok = client.post(f"{A}/verify-otp", json={"phone_number": "9876543210", "code": new})
    assert ok.status_code == 200
    again = client.post(f"{A}/verify-otp", json={"phone_number": "9876543210", "code": new})
    assert again.status_code == 401


def test_otp_request_rate_limited_per_number(client) -> None:
    for _ in range(5):
        assert (
            client.post(f"{A}/request-otp", json={"phone_number": "9876543210"}).status_code == 200
        )
    r = client.post(f"{A}/request-otp", json={"phone_number": "9876543210"})
    assert r.status_code == 429


def test_refresh_rotation_and_reuse_detection(client, farmer_token) -> None:
    tokens = farmer_token()
    r1 = client.post(f"{A}/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r1.status_code == 200
    rotated = r1.json()["refresh_token"]
    assert rotated != tokens["refresh_token"]
    # Reusing the old token revokes the whole family, including the rotated one.
    assert (
        client.post(f"{A}/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code
        == 401
    )
    assert client.post(f"{A}/refresh", json={"refresh_token": rotated}).status_code == 401


def test_logout_revokes_refresh_token(client, farmer_token) -> None:
    tokens = farmer_token()
    assert (
        client.post(f"{A}/logout", json={"refresh_token": tokens["refresh_token"]}).status_code
        == 200
    )
    assert (
        client.post(f"{A}/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code
        == 401
    )


def test_invalid_and_missing_tokens(client) -> None:
    assert client.get(f"{A}/me").status_code == 401
    r = client.get(f"{A}/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"


def test_admin_password_login_and_rbac(client, admin_headers, farmer_token) -> None:
    assert client.get("/api/v1/admin/dashboard", headers=admin_headers).status_code == 200
    farmer = farmer_token()
    assert client.get("/api/v1/admin/dashboard", headers=farmer["headers"]).status_code == 403
    # Admins cannot use farmer-only routes either.
    assert client.get("/api/v1/farmers/profile", headers=admin_headers).status_code == 403


def test_admin_wrong_password(client, admin_headers, db) -> None:
    r = client.post(f"{A}/login", json={"email": "admin@example.in", "password": "wrong"})
    assert r.status_code == 401
    admin = db.scalar(select(User).where(User.role == "admin"))
    assert admin.password_hash.startswith("$argon2")
