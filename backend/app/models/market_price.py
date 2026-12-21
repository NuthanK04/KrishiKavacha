from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin
from app.models.commodity import Commodity
from app.models.market import Market

PRICE = Numeric(12, 2)
PRICE_PER_KG = Numeric(12, 4)


class MarketPrice(TimestampMixin, Base):
    """One reported price observation, keeping both source and normalized values."""

    __tablename__ = "market_prices"
    __table_args__ = (
        UniqueConstraint(
            "market_id",
            "commodity_id",
            "variety",
            "grade",
            "price_date",
            "source",
            name="uq_market_prices_observation",
        ),
        Index("ix_market_prices_commodity_date", "commodity_id", "price_date"),
        Index("ix_market_prices_market_date", "market_id", "price_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), nullable=False)
    commodity_id: Mapped[int] = mapped_column(ForeignKey("commodities.id"), nullable=False)
    variety: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    grade: Mapped[str] = mapped_column(String(60), default="", nullable=False)

    # Values exactly as the source reported them, in original_unit.
    minimum_price: Mapped[Decimal | None] = mapped_column(PRICE)
    maximum_price: Mapped[Decimal | None] = mapped_column(PRICE)
    modal_price: Mapped[Decimal] = mapped_column(PRICE, nullable=False)
    original_unit: Mapped[str] = mapped_column(String(32), nullable=False)

    # Normalized values in normalized_unit (rupees per kg for weight-based produce).
    normalized_unit: Mapped[str] = mapped_column(String(32), nullable=False)
    minimum_price_per_kg: Mapped[Decimal | None] = mapped_column(PRICE_PER_KG)
    maximum_price_per_kg: Mapped[Decimal | None] = mapped_column(PRICE_PER_KG)
    modal_price_per_kg: Mapped[Decimal] = mapped_column(PRICE_PER_KG, nullable=False)

    price_date: Mapped[date] = mapped_column(Date, nullable=False)
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    source_record_identifier: Mapped[str | None] = mapped_column(String(128))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Demonstration rows are never presented as official prices.
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    market: Mapped[Market] = relationship()
    commodity: Mapped[Commodity] = relationship()
