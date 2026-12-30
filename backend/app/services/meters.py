from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Meter, Site
from app.services.errors import Conflict


def meter_of(session: Session, site_id: int) -> Meter | None:
    return session.scalar(select(Meter).where(Meter.site_id == site_id))


def connect_meter(
    session: Session, site: Site, external_id: str, low_balance_egp: Decimal
) -> Meter:
    if meter_of(session, site.id):
        raise Conflict("This site already has a meter")
    meter = Meter(
        site_id=site.id, external_id=external_id, low_balance_egp=low_balance_egp
    )
    session.add(meter)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise Conflict("This meter is already in use") from error
    return meter


def change_meter(session: Session, meter: Meter, changes: dict[str, object]) -> Meter:
    for field, value in changes.items():
        setattr(meter, field, value)
    session.commit()
    return meter


def disconnect_meter(session: Session, meter: Meter) -> None:
    """The database removes its history too."""
    session.delete(meter)
    session.commit()
