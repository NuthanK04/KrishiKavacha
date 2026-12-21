from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAtMixin
from app.models.commodity import Commodity
from app.models.enums import ReviewStatus
from app.models.market import Market


class PriceReport(CreatedAtMixin, Base):
    """An optional, anonymizable report of an unusually low offer. Names no trader."""

    __tablename__ = "price_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), nullable=False)
    commodity_id: Mapped[int] = mapped_column(ForeignKey("commodities.id"), nullable=False)
    offered_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    reference_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    description: Mapped[str | None] = mapped_column(Text)
    review_status: Mapped[str] = mapped_column(
        String(12), default=ReviewStatus.PENDING, index=True, nullable=False
    )
    admin_notes: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    market: Mapped[Market] = relationship()
    commodity: Mapped[Commodity] = relationship()
