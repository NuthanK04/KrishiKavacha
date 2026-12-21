"""Test fixtures.

Integration tests run against a real PostgreSQL database (the app uses
PostgreSQL-specific upserts). Set TEST_DATABASE_URL, or create the default:

    createdb -U postgres krishikavach_test

The schema is built by running the real Alembic migrations, so migrations are
tested too. Every test starts from empty tables plus seeded reference data.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from datetime import date

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.core.config import BACKEND_DIR, Settings
from app.core.rate_limit import limiter
from app.database.base import Base
from app.database.seed import seed_reference_data
from app.integrations.sms.mock_provider import MockSmsProvider
from app.main import create_app

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/krishikavach_test",
)


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "app_env": "test",
        "database_url": TEST_DATABASE_URL,
        "jwt_secret_key": "test-secret-key-for-unit-tests-only-0123456789",
        "otp_debug_echo": True,
        "price_stale_after_days": 2,
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)  # type: ignore[arg-type]


@pytest.fixture
def make_settings() -> Callable[..., Settings]:
    return _settings


@pytest.fixture(scope="session")
def migrated_engine():
    engine = create_engine(TEST_DATABASE_URL)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"PostgreSQL test database not reachable ({TEST_DATABASE_URL}): {exc}")
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.cmd_opts = type("Opts", (), {"x": [f"url={TEST_DATABASE_URL}"]})()
    command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def db_factory(migrated_engine) -> sessionmaker[Session]:
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with migrated_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    factory = sessionmaker(bind=migrated_engine, expire_on_commit=False, autoflush=False)
    with factory() as session:
        seed_reference_data(session)
        session.commit()
    return factory


@pytest.fixture
def db(db_factory) -> Iterator[Session]:
    session = db_factory()
    yield session
    session.rollback()
    session.close()


@pytest.fixture(autouse=True)
def _reset_state() -> Iterator[None]:
    limiter.reset()
    MockSmsProvider.outbox.clear()
    MockSmsProvider.fail_next.clear()
    yield


@pytest.fixture
def settings() -> Settings:
    return _settings()


@pytest.fixture
def app_factory(db_factory):
    def _make(**overrides: object):
        app = create_app(_settings(**overrides))
        app.state.session_factory = db_factory
        return app

    return _make


@pytest.fixture
def client(app_factory) -> Iterator[TestClient]:
    with TestClient(app_factory()) as test_client:
        yield test_client


# ---------------------------------------------------------------- data helpers


@pytest.fixture
def add_prices(db_factory, settings):
    """Insert official-looking TEST prices through the real ingestion pipeline."""
    from app.ingestion.pipeline import ingest
    from app.integrations.government.base import RawPriceRecord

    def _add(
        rows: list[dict], *, source: str = "TEST", is_demo: bool = False, today: date | None = None
    ):
        records = [
            RawPriceRecord(
                state=r.get("state", "Karnataka"),
                district=r.get("district", "Kolar"),
                market=r.get("market", "Kolar"),
                commodity=r.get("commodity", "Tomato"),
                variety=r.get("variety", "Local"),
                grade=r.get("grade", "FAQ"),
                arrival_date=r["date"].strftime("%d/%m/%Y"),
                min_price=str(r.get("min", r["modal"])),
                max_price=str(r.get("max", r["modal"])),
                modal_price=str(r["modal"]),
                unit=r.get("unit", "rs/quintal"),
                source=source,
            )
            for r in rows
        ]
        with db_factory() as session:
            log = ingest(
                session,
                records,
                source=source,
                trigger="csv",
                today=today or date.today(),
                is_demo=is_demo,
            )
            session.commit()
            return log

    return _add


@pytest.fixture
def farmer_token(client) -> Callable[..., dict]:
    def _login(phone: str = "9876543210", **register: object) -> dict:
        body = {
            "phone_number": phone,
            "full_name": "Test Farmer",
            "preferred_language": "en",
            "sms_consent": True,
            **register,
        }
        r = client.post("/api/v1/auth/register", json=body)
        assert r.status_code == 201, r.text
        otp = r.json()["debug_otp"]
        r = client.post("/api/v1/auth/verify-otp", json={"phone_number": phone, "code": otp})
        assert r.status_code == 200, r.text
        tokens = r.json()
        tokens["headers"] = {"Authorization": f"Bearer {tokens['access_token']}"}
        return tokens

    return _login


@pytest.fixture
def admin_headers(client, db_factory) -> dict:
    from app.core.security import hash_password
    from app.models import User

    with db_factory() as session:
        session.add(
            User(
                email="admin@example.in",
                password_hash=hash_password("Admin-Pass-2026!"),
                role="admin",
                is_active=True,
                is_verified=True,
                full_name="Admin",
            )
        )
        session.commit()
    r = client.post(
        "/api/v1/auth/login", json={"email": "admin@example.in", "password": "Admin-Pass-2026!"}
    )
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
