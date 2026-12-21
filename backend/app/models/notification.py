from __future__ import annotations

from datetime import datetime, time
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import Language, NotificationFrequency

if TYPE_CHECKING:
    from app.models.user import User


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    preferred_language: Mapped[str] = mapped_column(
        String(4), default=Language.KANNADA, nullable=False
    )
    notification_time: Mapped[time] = mapped_column(Time, default=time(7, 0), nullable=False)
    timezone: Mapped[str] = mapped_column(String(40), default="Asia/Kolkata", nullable=False)
    frequency: Mapped[str] = mapped_column(
        String(16), default=NotificationFrequency.DAILY, nullable=False
    )
    # Percent change in modal price that triggers an on_change alert.
    price_change_threshold: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("10.00"), nullable=False
    )
    # If today's prices are not published by the cutoff, send clearly dated older prices.
    send_last_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sms_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    unsubscribed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    farmer: Mapped[User] = relationship(back_populates="notification_preference")

    @property
    def can_receive_sms(self) -> bool:
        return self.sms_enabled and self.consent_at is not None and self.unsubscribed_at is None
