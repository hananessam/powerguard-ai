from enum import StrEnum

from sqlalchemy import ForeignKey, ForeignKeyConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Record, one_of


class SpaceKind(StrEnum):
    BUILDING = "building"
    FLOOR = "floor"
    ROOM = "room"


class Space(Record):
    __tablename__ = "spaces"
    __table_args__ = (
        UniqueConstraint("id", "site_id"),
        # Pointing at the pair keeps a child in the same site as its parent.
        ForeignKeyConstraint(
            ["parent_id", "site_id"], ["spaces.id", "spaces.site_id"], ondelete="CASCADE"
        ),
    )

    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="CASCADE"), index=True
    )
    parent_id: Mapped[int | None] = mapped_column(index=True)
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[SpaceKind] = mapped_column(one_of(SpaceKind, "kind"))
