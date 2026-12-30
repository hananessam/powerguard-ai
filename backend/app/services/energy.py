from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Device, EnergyReading
from app.services.errors import Invalid

PERIOD = timedelta(minutes=15)


def save_readings(
    session: Session,
    device: Device,
    readings: Sequence[tuple[datetime, Decimal]],
    now: datetime,
) -> int:
    """How many were new. A period that is already saved keeps its first value."""
    if any(period_start > now - PERIOD for period_start, _ in readings):
        raise Invalid("A period has not ended yet")
    query = (
        insert(EnergyReading)
        .values(
            [
                {"device_id": device.id, "period_start": period_start, "kwh": kwh}
                for period_start, kwh in readings
            ]
        )
        .on_conflict_do_nothing()
        .returning(EnergyReading.id)
    )
    accepted = len(session.scalars(query).all())
    session.commit()
    return accepted
