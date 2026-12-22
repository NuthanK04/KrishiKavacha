"""Unversioned service endpoints: root, liveness and readiness."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel

from app.core.dependencies import SettingsDep
from app.database.session import check_database

router = APIRouter(tags=["health"])

CheckStatus = Literal["ok", "failed", "not_configured", "not_implemented"]


class RootResponse(BaseModel):
    name: str
    tagline: str
    version: str
    docs_url: str | None


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
    environment: str
    timestamp: datetime


class ReadinessCheck(BaseModel):
    status: CheckStatus
    detail: str


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    checks: dict[str, ReadinessCheck]
    timestamp: datetime


@router.get("/", response_model=RootResponse)
def root(settings: SettingsDep) -> RootResponse:
    return RootResponse(
        name=settings.app_name,
        tagline="Right Price. Fair Trade. Empowered Farmers.",
        version=settings.app_version,
        docs_url=None if settings.is_production else "/docs",
    )


@router.get("/health", response_model=HealthResponse)
def health(settings: SettingsDep) -> HealthResponse:
    """Liveness: the process is up and serving requests. Does not touch dependencies."""
    return HealthResponse(
        status="ok",
        version=settings.app_version,
        environment=settings.app_env.value,
        timestamp=datetime.now(UTC),
    )


@router.get("/ready", response_model=ReadinessResponse)
def ready(settings: SettingsDep, request: Request, response: Response) -> ReadinessResponse:
    """Readiness: can this instance do useful work?

    Only checks with status 'failed' (currently: the database) make the service
    not ready. Missing optional configuration is reported, not failed.
    """
    db_ok, db_detail = check_database(request.app.state.engine)
    checks = {
        "configuration": ReadinessCheck(status="ok", detail="Settings loaded and validated"),
        "database": ReadinessCheck(status="ok" if db_ok else "failed", detail=db_detail),
        "government_data_api": ReadinessCheck(
            status="ok" if settings.live_source_configured else "not_configured",
            detail="DATA_GOV_API_KEY is set (direct api.data.gov.in)"
            if settings.data_gov_configured
            else (
                f"Using keyless AGMARKNET mirror ({settings.mandi_api_base_url}); "
                "set DATA_GOV_API_KEY for direct api.data.gov.in"
                if settings.mandi_api_enabled
                else "DATA_GOV_API_KEY is empty and MANDI_API_ENABLED=false; ingestion disabled"
            ),
        ),
        "sms": ReadinessCheck(
            status="ok",
            detail=(
                f"provider={settings.sms_provider.value}, sending_enabled={settings.sms_enabled}"
            ),
        ),
    }
    is_ready = all(check.status != "failed" for check in checks.values())
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(
        status="ready" if is_ready else "not_ready",
        checks=checks,
        timestamp=datetime.now(UTC),
    )
