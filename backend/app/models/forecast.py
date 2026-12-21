from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class PriceForecast(Base):
    """Model output. Always displayed as an estimate, never as an official price."""

    __tablename__ = "price_forecasts"
    __table_args__ = (
        UniqueConstraint("market_id", "commodity_id", "forecast_date", "model_version"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), index=True, nullable=False)
    commodity_id: Mapped[int] = mapped_column(ForeignKey("commodities.id"), nullable=False)
    predicted_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    lower_bound: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    upper_bound: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    forecast_date: Mapped[date] = mapped_column(Date, nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    model_version: Mapped[str] = mapped_column(String(60), nullable=False)
    metrics: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
