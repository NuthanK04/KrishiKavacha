from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app


def test_root_returns_identity(client: TestClient) -> None:
    body = client.get("/").json()
    assert body["name"] == "KrishiKavach"
    assert body["tagline"] == "Right Price. Fair Trade. Empowered Farmers."
    assert body["docs_url"] == "/docs"


def test_health_is_ok(client: TestClient) -> None:
    body = client.get("/health").json()
    assert body == {**body, "status": "ok", "environment": "test", "version": "1.0.0"}


def test_ready_checks_database(client: TestClient) -> None:
    response = client.get("/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"]["status"] == "ok"
    assert body["checks"]["government_data_api"]["status"] == "ok"
    assert "mirror" in body["checks"]["government_data_api"]["detail"]
    assert "provider=mock" in body["checks"]["sms"]["detail"]


def test_ready_reports_not_configured_when_all_sources_disabled(app_factory) -> None:
    with TestClient(app_factory(mandi_api_enabled=False, data_gov_api_key="")) as client:
        response = client.get("/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["checks"]["government_data_api"]["status"] == "not_configured"


def test_ready_fails_when_database_unreachable(make_settings) -> None:
    app = create_app(
        make_settings(database_url="postgresql+psycopg://nobody:wrong@127.0.0.1:1/none")
    )
    with TestClient(app) as client:
        response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["checks"]["database"]["status"] == "failed"


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
    assert response.json()["request_id"]


def test_security_and_request_id_headers(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "abc-123"})
    assert response.headers["X-Request-ID"] == "abc-123"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"


def test_unsafe_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "bad id with spaces"})
    assert len(response.headers["X-Request-ID"]) == 32


def test_cors_allows_frontend_origin_only(client: TestClient) -> None:
    ok = client.options(
        "/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = client.options(
        "/health",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in bad.headers


def test_docs_hidden_in_production(make_settings) -> None:
    settings = make_settings(
        app_env="production", debug=False, jwt_secret_key="x" * 48, otp_debug_echo=False
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/").json()["docs_url"] is None
        assert "Strict-Transport-Security" in client.get("/health").headers
