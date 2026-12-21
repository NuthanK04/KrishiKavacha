from __future__ import annotations

from fastapi import APIRouter, Request, status

from app.core.dependencies import DbDep, FarmerDep, OptionalUserDep, SettingsDep, client_ip
from app.core.rate_limit import limiter
from app.schemas.farmer import ReportCreate, ReportOut
from app.services import farmer_service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_report(
    body: ReportCreate, request: Request, db: DbDep, settings: SettingsDep, user: OptionalUserDep
) -> ReportOut:
    """Report an unusually low offer. Do not include trader names or phone numbers."""
    limiter.check(f"report:{client_ip(request)}", limit=10, window_seconds=3600)
    return farmer_service.create_report(db, settings, user, body)


@router.get("/me", response_model=list[ReportOut])
def my_reports(user: FarmerDep, db: DbDep) -> list[ReportOut]:
    """Only reports submitted with anonymous=false are linked to your account."""
    return farmer_service.my_reports(db, user)
