from enum import StrEnum

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Record, one_of


class SiteType(StrEnum):
    HOME = "home"
    UNIVERSITY = "university"
    STUDENT_HOUSING = "student_housing"


class Site(Record):
    __tablename__ = "sites"

    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    type: Mapped[SiteType] = mapped_column(one_of(SiteType, "type"))
