from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, Identity, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Record(Base):
    """What every table has."""

    __abstract__ = True

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


def one_of(choices: type[StrEnum], name: str) -> Enum:
    """A text column that the database limits to the values of `choices`."""
    return Enum(
        choices,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=30,
        values_callable=lambda members: [member.value for member in members],
    )
