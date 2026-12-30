from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Record


class Meter(Record):
    __tablename__ = "meters"

    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="CASCADE"), unique=True
    )
    external_id: Mapped[str] = mapped_column(String(100), unique=True)
    low_balance_egp: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=Decimal(50), server_default="50"
    )
