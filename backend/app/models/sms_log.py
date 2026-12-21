from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, CreatedAtMixin
from app.models.enums import DeliveryStatus, SmsDirection


class SmsLog(CreatedAtMixin, Base):
    __tablename__ = "sms_logs"
    __table_args__ = (Index("ix_sms_logs_status_created", "delivery_status", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    # Needed to deliver and retry; masked everywhere it is displayed or logged.
    phone_number: Mapped[str] = mapped_column(String(16), nullable=False)
    direction: Mapped[str] = mapped_column(String(10), default=SmsDirection.OUTBOUND)
    message_type: Mapped[str] = mapped_column(String(20), nullable=False)
    # OTP codes are never stored: OTP rows hold a redacted placeholder.
    message: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(4), default="en")
    encoding: Mapped[str] = mapped_column(String(8), default="GSM-7")
    segments: Mapped[int] = mapped_column(Integer, default=1)
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal("0"))
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    provider_message_id: Mapped[str | None] = mapped_column(String(100), index=True)
    delivery_status: Mapped[str] = mapped_column(String(12), default=DeliveryStatus.QUEUED)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    # Unique key (e.g. "daily:<farmer>:<date>") guarantees at most one alert per period.
    deduplication_key: Mapped[str | None] = mapped_column(String(120), unique=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_message: Mapped[str | None] = mapped_column(String(500))
