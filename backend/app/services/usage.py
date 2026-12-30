from bisect import bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Device, EnergyReading, Site, Space
from app.services import cairo_time
from app.services.balances import changes_between
from app.services.devices import list_devices
from app.services.errors import Invalid
from app.services.spaces import list_spaces

HOUR = timedelta(hours=1)
MOST_DAYS = 92
MOST_DAYS_BY_HOUR = 7


class GroupBy(StrEnum):
    HOUR = "hour"
    DAY = "day"


@dataclass(frozen=True)
class DateRange:
    """Whole days in Cairo. Both dates are included."""

    first: date
    last: date

    @property
    def days(self) -> int:
        return (self.last - self.first).days + 1

    @property
    def start(self) -> datetime:
        return cairo_time.start_of(self.first)

    @property
    def end(self) -> datetime:
        return cairo_time.start_of(self.last + timedelta(days=1))

    def check(self, most_days: int = MOST_DAYS) -> None:
        if self.days < 1:
            raise Invalid("The first date is after the last")
        if self.days > most_days:
            raise Invalid(f"At most {most_days} days")


@dataclass(frozen=True)
class UsagePoint:
    start: datetime
    kwh: Decimal | None
    spending_egp: Decimal | None


@dataclass(frozen=True)
class Share:
    id: int
    name: str
    parent_id: int | None
    kwh: Decimal | None
    percent: Decimal | None


def usage_points(
    session: Session, site: Site, dates: DateRange, group_by: GroupBy
) -> list[UsagePoint]:
    by_hour = group_by == GroupBy.HOUR
    dates.check(MOST_DAYS_BY_HOUR if by_hour else MOST_DAYS)
    starts = _hours_of(dates) if by_hour else _days_of(dates)
    changes = changes_between(session, site.id, dates.start, dates.end)
    kwh = _sum_by_start(starts, kwh_by_hour(session, site, dates.start, dates.end))
    spending = _sum_by_start(starts, ((c.at, c.spent_egp) for c in changes))
    return [UsagePoint(start, kwh.get(start), spending.get(start)) for start in starts]


def share_by_device(session: Session, site: Site, dates: DateRange) -> list[Share]:
    """The parent of a device is its space."""
    dates.check()
    used = kwh_by_device(session, site, dates.start, dates.end)
    total = sum(used.values(), Decimal(0))
    return [
        _share(device.id, device.name, device.space_id, used.get(device.id), total)
        for device in list_devices(session, site)
        if device.is_active or device.id in used
    ]


def share_by_space(session: Session, site: Site, dates: DateRange) -> list[Share]:
    """A space includes everything inside it."""
    dates.check()
    used = kwh_by_device(session, site, dates.start, dates.end)
    total = sum(used.values(), Decimal(0))
    spaces = list_spaces(session, site)
    parents = {space.id: space.parent_id for space in spaces}

    inside: dict[int, Decimal] = {}
    for device in list_devices(session, site):
        if device.id not in used:
            continue
        space_id: int | None = device.space_id
        while space_id is not None:
            inside[space_id] = inside.get(space_id, Decimal(0)) + used[device.id]
            space_id = parents[space_id]
    return [
        _share(space.id, space.name, space.parent_id, inside.get(space.id), total)
        for space in spaces
    ]


def kwh_by_device(
    session: Session, site: Site, start: datetime, end: datetime
) -> dict[int, Decimal]:
    """Only the devices that sent something. An end is never included."""
    query = (
        select(EnergyReading.device_id, func.sum(EnergyReading.kwh))
        .where(*readings_of(site, start, end))
        .group_by(EnergyReading.device_id)
    )
    return {device_id: kwh for device_id, kwh in session.execute(query)}


def kwh_by_hour(
    session: Session, site: Site, start: datetime, end: datetime
) -> list[tuple[datetime, Decimal]]:
    """Only the hours with a reading. In Cairo too, an hour starts at minute 0."""
    hour = func.date_trunc("hour", EnergyReading.period_start)
    query = (
        select(hour, func.sum(EnergyReading.kwh))
        .where(*readings_of(site, start, end))
        .group_by(hour)
    )
    return [(start, kwh) for start, kwh in session.execute(query)]


def device_ids_of(site: Site):
    """A subquery, to filter readings by site."""
    return (
        select(Device.id)
        .join(Space, Space.id == Device.space_id)
        .where(Space.site_id == site.id)
    )


def readings_of(site: Site, start: datetime, end: datetime):
    return (
        EnergyReading.device_id.in_(device_ids_of(site)),
        EnergyReading.period_start >= start,
        EnergyReading.period_start < end,
    )


def _days_of(dates: DateRange) -> list[datetime]:
    return [
        cairo_time.start_of(dates.first + timedelta(days=number))
        for number in range(dates.days)
    ]


def _hours_of(dates: DateRange) -> list[datetime]:
    count = (dates.end - dates.start) // HOUR
    return [dates.start + HOUR * number for number in range(count)]


def _sum_by_start(
    starts: Sequence[datetime], values: Iterable[tuple[datetime, Decimal]]
) -> dict[datetime, Decimal]:
    """Adds each value to the last start that is not after it. A start with no
    value is left out, because nothing measured is not the same as zero."""
    sums: dict[datetime, Decimal] = {}
    for moment, value in values:
        start = starts[bisect_right(starts, moment) - 1]
        sums[start] = sums.get(start, Decimal(0)) + value
    return sums


def _share(
    id: int, name: str, parent_id: int | None, kwh: Decimal | None, total: Decimal
) -> Share:
    percent = None
    if kwh is not None and total > 0:
        percent = (kwh * 100 / total).quantize(Decimal("0.1"))
    return Share(id, name, parent_id, kwh, percent)
