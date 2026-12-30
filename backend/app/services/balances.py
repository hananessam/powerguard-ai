from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from itertools import pairwise

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BalanceReading, Meter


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


def last_balance(session: Session, site_id: int) -> BalanceReading | None:
    query = (
        select(BalanceReading)
        .join(Meter, Meter.id == BalanceReading.meter_id)
        .where(Meter.site_id == site_id)
        .order_by(BalanceReading.read_at.desc())
        .limit(1)
    )
    return session.scalar(query)


def changes_between(
    session: Session, site_id: int, start: datetime, end: datetime
) -> list[BalanceChange]:
    """The changes whose later reading is from `start` to just before `end`."""
    of_site = (
        select(BalanceReading.read_at, BalanceReading.balance_egp)
        .join(Meter, Meter.id == BalanceReading.meter_id)
        .where(Meter.site_id == site_id)
    )
    # The first change also needs the reading before it.
    before = session.execute(
        of_site.where(BalanceReading.read_at < start)
        .order_by(BalanceReading.read_at.desc())
        .limit(1)
    )
    inside = session.execute(
        of_site.where(
            BalanceReading.read_at >= start, BalanceReading.read_at < end
        ).order_by(BalanceReading.read_at)
    )
    return list(balance_changes([*before, *inside]))
