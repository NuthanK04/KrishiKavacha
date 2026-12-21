from __future__ import annotations

from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, CreatedAtMixin

MONEY = Numeric(14, 2)


class TraderOfferCheck(CreatedAtMixin, Base):
    __tablename__ = "trader_offer_checks"

    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    market_price_id: Mapped[int | None] = mapped_column(ForeignKey("market_prices.id"))
    commodity_id: Mapped[int] = mapped_column(ForeignKey("commodities.id"), nullable=False)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id"), nullable=False)
    variety: Mapped[str | None] = mapped_column(String(120))
    grade: Mapped[str | None] = mapped_column(String(60))
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    offered_price: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    reference_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    transportation_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    commission: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    other_costs: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    percentage_difference: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    estimated_net_difference: Mapped[Decimal | None] = mapped_column(MONEY)
    assessment: Mapped[str] = mapped_column(String(30), nullable=False)
