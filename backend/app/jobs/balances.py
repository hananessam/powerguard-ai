import logging
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import BalanceReading, Meter, Site
from app.services.alerts import alert_about_balance
from app.services.meter_client import MeterClient, MeterUnavailable

logger = logging.getLogger(__name__)


def read_all_meters(session: Session, client: MeterClient) -> None:
    """Saves one balance for each meter that answers, then checks its alerts. One that
    fails is logged and asked again at the next run; it does not stop the others."""
    meters = session.execute(select(Meter.id, Meter.external_id, Meter.site_id)).all()
    # Ends the transaction, so no connection is held while a meter is slow.
    session.commit()
    for meter_id, external_id, site_id in meters:
        try:
            balance_egp, read_at = client.read_balance(external_id)
            if _save_balance(session, meter_id, balance_egp, read_at):
                alert_about_balance(session, session.get_one(Site, site_id))
        except MeterUnavailable as error:
            logger.warning("Meter %s gave no balance: %s", meter_id, error)
        except Exception:
            session.rollback()
            logger.exception("Reading meter %s or its alerts failed", meter_id)


def _save_balance(
    session: Session, meter_id: int, balance_egp: Decimal, read_at: datetime
) -> bool:
    """False when the reading of that time is already saved."""
    new_id = session.scalar(
        insert(BalanceReading)
        .values(meter_id=meter_id, balance_egp=balance_egp, read_at=read_at)
        .on_conflict_do_nothing()
        .returning(BalanceReading.id)
    )
    session.commit()
    return new_id is not None
