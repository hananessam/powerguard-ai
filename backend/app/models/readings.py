from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Record


class BalanceReading(Record):
    """What a meter said its balance was at one time."""

    __tablename__ = "balance_readings"
    __table_args__ = (UniqueConstraint("meter_id", "read_at"),)

    meter_id: Mapped[int] = mapped_column(ForeignKey("meters.id", ondelete="CASCADE"))
    balance_egp: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class EnergyReading(Record):
    """What one device used in the 15 minutes that begin at `period_start`."""

    __tablename__ = "energy_readings"
    __table_args__ = (UniqueConstraint("device_id", "period_start"),)

    device_id: Mapped[int] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kwh: Mapped[Decimal] = mapped_column(Numeric(10, 3))
