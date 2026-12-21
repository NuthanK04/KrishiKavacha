from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin
from app.models.commodity import Commodity
from app.models.market import Market


class Subscription(TimestampMixin, Base):
    """A farmer's interest in one commodity at one market."""

    __tablename__ = "subscriptions"
    __table_args__ = (UniqueConstraint("farmer_id", "commodity_id", "market_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    commodity_id: Mapped[int] = mapped_column(ForeignKey("commodities.id"), nullable=False)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    commodity: Mapped[Commodity] = relationship()
    market: Mapped[Market] = relationship()
