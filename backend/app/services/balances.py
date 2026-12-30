import logging
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from itertools import pairwise

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import BalanceReading, Meter
from app.services.meter_client import MeterClient, MeterUnavailable

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BalanceChange:
    """What happened between two readings. It belongs to the later one."""

    at: datetime
    spent_egp: Decimal
    recharged_egp: Decimal


def balance_changes(
    readings: Iterable[tuple[datetime, Decimal]],
) -> Iterator[BalanceChange]:
    """From readings in time order: a fall is spending and a rise is a recharge."""
    for (_, before), (at, after) in pairwise(readings):
        yield BalanceChange(
            at=at,
            spent_egp=max(before - after, Decimal(0)),
            recharged_egp=max(after - before, Decimal(0)),
        )


def read_all_meters(session: Session, client: MeterClient) -> None:
    """Saves one balance for each meter that answers. One that fails is logged and
    asked again at the next run; it does not stop the others."""
    meters = session.execute(select(Meter.id, Meter.external_id)).all()
    # Ends the transaction, so no connection is held while a meter is slow.
    session.commit()
    for meter_id, external_id in meters:
        try:
            balance_egp, read_at = client.read_balance(external_id)
            _save_balance(session, meter_id, balance_egp, read_at)
        except MeterUnavailable as error:
            logger.warning("Meter %s gave no balance: %s", meter_id, error)
        except Exception:
            session.rollback()
            logger.exception("The balance of meter %s was not saved", meter_id)


def _save_balance(
    session: Session, meter_id: int, balance_egp: Decimal, read_at: datetime
) -> None:
    session.execute(
        insert(BalanceReading)
        .values(meter_id=meter_id, balance_egp=balance_egp, read_at=read_at)
        .on_conflict_do_nothing()
    )
    session.commit()
