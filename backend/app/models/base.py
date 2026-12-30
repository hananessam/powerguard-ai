from datetime import datetime

from sqlalchemy import DateTime, Identity, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Record(Base):
    """What every table has."""

    __abstract__ = True

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
