from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin
from app.models.enums import Language
from app.models.location import District, State

if TYPE_CHECKING:
    from app.models.user import User


class FarmerProfile(TimestampMixin, Base):
    __tablename__ = "farmer_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    state_id: Mapped[int | None] = mapped_column(ForeignKey("states.id"))
    district_id: Mapped[int | None] = mapped_column(ForeignKey("districts.id"))
    village: Mapped[str | None] = mapped_column(String(120))
    preferred_language: Mapped[str] = mapped_column(
        String(4), default=Language.KANNADA, nullable=False
    )

    user: Mapped[User] = relationship(back_populates="farmer_profile")
    state: Mapped[State | None] = relationship()
    district: Mapped[District | None] = relationship()
