from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import CommodityCategory


class Commodity(Base):
    __tablename__ = "commodities"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Canonical English name as used by AGMARKNET, e.g. "Tomato".
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    kannada_name: Mapped[str | None] = mapped_column(String(120))
    hindi_name: Mapped[str | None] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(
        String(16), default=CommodityCategory.OTHER, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    aliases: Mapped[list[CommodityAlias]] = relationship(
        back_populates="commodity", cascade="all, delete-orphan"
    )

    def localized_name(self, language: str) -> str:
        if language == "kn" and self.kannada_name:
            return self.kannada_name
        if language == "hi" and self.hindi_name:
            return self.hindi_name
        return self.name


class CommodityAlias(Base):
    """Alternative names (source spellings, Kannada/Hindi words, SMS keywords)."""

    __tablename__ = "commodity_aliases"

    id: Mapped[int] = mapped_column(primary_key=True)
    commodity_id: Mapped[int] = mapped_column(
        ForeignKey("commodities.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # Stored normalized (lower case, single spaces).
    alias: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    language: Mapped[str] = mapped_column(String(4), default="en", nullable=False)

    commodity: Mapped[Commodity] = relationship(back_populates="aliases")
