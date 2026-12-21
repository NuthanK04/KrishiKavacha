from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.core.dependencies import AdminDep, DbDep, SettingsDep
from app.core.exceptions import NotFoundError
from app.jobs.fetch_prices import run_fetch_prices
from app.models import IngestionLog, PriceReport, SmsLog, Subscription, User
from app.models.enums import UserRole
from app.schemas.common import Message, Num
from app.schemas.farmer import ReportOut, ReportReview
from app.services import analytics_service
from app.services.audit import audit
from app.services.farmer_service import _report_out
from app.utils.date_utils import utcnow
from app.utils.pagination import PageDep
from app.utils.phone import mask_phone

router = APIRouter(prefix="/admin", tags=["admin"])


class AdminFarmer(BaseModel):
    id: int
    full_name: str | None
    phone_number_masked: str
    district_name: str | None
    preferred_language: str | None
    is_verified: bool
    is_active: bool
    sms_enabled: bool
    subscriptions: int
    created_at: datetime


class FarmerPage(BaseModel):
    items: list[AdminFarmer]
    total: int
    page: int
    page_size: int


class IngestionLogOut(BaseModel):
    id: int
    source: str
    trigger: str
    status: str
    started_at: datetime
    completed_at: datetime | None
    records_fetched: int
    records_inserted: int
    records_updated: int
    records_rejected: int
    error_message: str | None
    details: dict | None


class SmsLogOut(BaseModel):
    id: int
    phone_number_masked: str
    direction: str
    message_type: str
    message: str
    language: str
    encoding: str
    segments: int
    estimated_cost: Num
    provider: str
    delivery_status: str
    retry_count: int
    sent_at: datetime | None
    delivered_at: datetime | None
    error_message: str | None
    created_at: datetime


@router.get("/dashboard")
def dashboard(_: AdminDep, db: DbDep, settings: SettingsDep) -> dict:
    return analytics_service.admin_dashboard(db, settings)


@router.get("/farmers", response_model=FarmerPage)
def farmers(
    _: AdminDep, db: DbDep, page: PageDep, q: Annotated[str | None, Query(max_length=80)] = None
) -> FarmerPage:
    stmt = select(User).where(User.role == UserRole.FARMER)
    if q:
        stmt = stmt.where(func.lower(User.full_name).like(f"%{q.lower()}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    users = db.scalars(
        stmt.options(selectinload(User.farmer_profile), selectinload(User.notification_preference))
        .order_by(User.created_at.desc())
        .offset(page.offset)
        .limit(page.page_size)
    ).all()
    counts = dict(
        db.execute(
            select(Subscription.farmer_id, func.count())
            .where(Subscription.farmer_id.in_([u.id for u in users]))
            .group_by(Subscription.farmer_id)
        ).all()
    )
    items = [
        AdminFarmer(
            id=u.id,
            full_name=u.full_name,
            phone_number_masked=mask_phone(u.phone_number),
            district_name=u.farmer_profile.district.name
            if u.farmer_profile and u.farmer_profile.district
            else None,
            preferred_language=u.farmer_profile.preferred_language if u.farmer_profile else None,
            is_verified=u.is_verified,
            is_active=u.is_active,
            sms_enabled=bool(
                u.notification_preference and u.notification_preference.can_receive_sms
            ),
            subscriptions=counts.get(u.id, 0),
            created_at=u.created_at,
        )
        for u in users
    ]
    return FarmerPage(items=items, total=total, page=page.page, page_size=page.page_size)


@router.get("/ingestion-logs", response_model=list[IngestionLogOut])
def ingestion_logs(
    _: AdminDep,
    db: DbDep,
    page: PageDep,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
):
    stmt = select(IngestionLog).order_by(IngestionLog.started_at.desc())
    if status_filter:
        stmt = stmt.where(IngestionLog.status == status_filter)
    logs = db.scalars(stmt.offset(page.offset).limit(page.page_size)).all()
    return [IngestionLogOut.model_validate(log, from_attributes=True) for log in logs]


@router.get("/sms-logs", response_model=list[SmsLogOut])
def sms_logs(
    _: AdminDep,
    db: DbDep,
    page: PageDep,
    delivery_status: str | None = None,
    message_type: str | None = None,
):
    stmt = select(SmsLog).order_by(SmsLog.created_at.desc())
    if delivery_status:
        stmt = stmt.where(SmsLog.delivery_status == delivery_status)
    if message_type:
        stmt = stmt.where(SmsLog.message_type == message_type)
    logs = db.scalars(stmt.offset(page.offset).limit(page.page_size)).all()
    return [
        SmsLogOut(
            id=log.id,
            phone_number_masked=mask_phone(log.phone_number),
            direction=log.direction,
            message_type=log.message_type,
            message=log.message,
            language=log.language,
            encoding=log.encoding,
            segments=log.segments,
            estimated_cost=log.estimated_cost or Decimal("0"),
            provider=log.provider,
            delivery_status=log.delivery_status,
            retry_count=log.retry_count,
            sent_at=log.sent_at,
            delivered_at=log.delivered_at,
            error_message=log.error_message,
            created_at=log.created_at,
        )
        for log in logs
    ]


@router.get("/reports", response_model=list[ReportOut])
def reports(_: AdminDep, db: DbDep, page: PageDep, review_status: str | None = "pending"):
    stmt = select(PriceReport).order_by(PriceReport.created_at.desc())
    if review_status:
        stmt = stmt.where(PriceReport.review_status == review_status)
    return [_report_out(r) for r in db.scalars(stmt.offset(page.offset).limit(page.page_size))]


@router.patch("/reports/{report_id}", response_model=ReportOut)
def review_report(report_id: int, body: ReportReview, admin: AdminDep, db: DbDep) -> ReportOut:
    report = db.get(PriceReport, report_id)
    if report is None:
        raise NotFoundError("Report not found")
    report.review_status = body.review_status
    report.admin_notes = body.admin_notes
    report.reviewed_at = utcnow()
    audit(
        db,
        "admin.report_reviewed",
        user_id=admin.id,
        resource_type="price_report",
        resource_id=report.id,
        details={"status": body.review_status},
    )
    db.flush()
    return _report_out(report)


@router.post("/refresh-prices", response_model=Message, status_code=status.HTTP_202_ACCEPTED)
def refresh_prices(
    admin: AdminDep, db: DbDep, settings: SettingsDep, request: Request, background: BackgroundTasks
) -> Message:
    audit(db, "admin.refresh_prices", user_id=admin.id)
    if not settings.data_gov_configured:
        return Message(message="DATA_GOV_API_KEY is not configured; nothing to refresh.")
    background.add_task(
        run_fetch_prices, settings, request.app.state.session_factory, trigger="manual"
    )
    return Message(message="Price refresh started. Check the ingestion logs for the result.")


@router.get("/system-health")
def system_health(_: AdminDep, db: DbDep, settings: SettingsDep) -> dict:
    return analytics_service.system_health(db, settings)
