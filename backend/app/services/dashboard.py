from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.models import EnergyReading, Site
from app.services import cairo_time
from app.services.balances import BalanceChange, changes_between, last_balance
from app.services.insights import site_days_left
from app.services.meters import meter_of
from app.services.notifications import count_unread
from app.services.usage import device_ids_of

STALE_AFTER = timedelta(hours=1)


@dataclass(frozen=True)
class LastBalance:
    egp: Decimal
    read_at: datetime
    is_stale: bool


@dataclass(frozen=True)
class Totals:
    """`None` when nothing was measured in that time."""

    today: Decimal | None
    week: Decimal | None
    month: Decimal | None


@dataclass(frozen=True)
class Dashboard:
    balance: LastBalance | None
    days_left: float | None
    spending_egp: Totals | None
    use_kwh: Totals | None
    unread_notifications: int


@dataclass(frozen=True)
class _Starts:
    today: datetime
    week: datetime
    month: datetime

    @classmethod
    def at(cls, now: datetime) -> "_Starts":
        today = cairo_time.today(now)
        return cls(
            today=cairo_time.start_of(today),
            week=cairo_time.start_of(cairo_time.first_day_of_week(today)),
            month=cairo_time.start_of(cairo_time.first_day_of_month(today)),
        )


def build_dashboard(session: Session, site: Site, now: datetime) -> Dashboard:
    starts = _Starts.at(now)
    return Dashboard(
        balance=_balance(session, site, now),
        days_left=site_days_left(session, site, now),
        spending_egp=_spending(session, site, starts, now),
        use_kwh=_use(session, site, starts, now),
        unread_notifications=count_unread(session, site),
    )


def _balance(session: Session, site: Site, now: datetime) -> LastBalance | None:
    last = last_balance(session, site.id)
    if last is None:
        return None
    is_stale = now - last.read_at > STALE_AFTER
    return LastBalance(last.balance_egp, last.read_at, is_stale)


def _spending(
    session: Session, site: Site, starts: _Starts, now: datetime
) -> Totals | None:
    if meter_of(session, site.id) is None:
        return None
    # The week can begin in the month before.
    first = min(starts.week, starts.month)
    just_after_now = now + timedelta(microseconds=1)
    changes = changes_between(session, site.id, first, just_after_now)
    return Totals(
        today=_spent_since(starts.today, changes),
        week=_spent_since(starts.week, changes),
        month=_spent_since(starts.month, changes),
    )


def _spent_since(start: datetime, changes: Iterable[BalanceChange]) -> Decimal | None:
    spent = [change.spent_egp for change in changes if change.at >= start]
    return sum(spent, Decimal(0)) if spent else None


def _use(session: Session, site: Site, starts: _Starts, now: datetime) -> Totals | None:
    of_site = EnergyReading.device_id.in_(device_ids_of(site))
    if not session.scalar(select(exists().where(of_site))):
        return None

    def since(start: datetime):
        return func.sum(EnergyReading.kwh).filter(EnergyReading.period_start >= start)

    query = select(since(starts.today), since(starts.week), since(starts.month)).where(
        of_site,
        EnergyReading.period_start >= min(starts.week, starts.month),
        EnergyReading.period_start <= now,
    )
    return Totals(*session.execute(query).one())
