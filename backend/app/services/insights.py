"""Prepares the data for the AI module, and calls it."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import ai
from app.models import EnergyReading, Site
from app.services import cairo_time
from app.services.balances import changes_between, last_balance
from app.services.devices import list_devices
from app.services.usage import kwh_by_device, kwh_by_hour, readings_of

# Longer than the 14 complete days that a forecast uses, as some may be missing.
DAYS_FOR_FORECAST = 30
# Yesterday's hours are compared with the 14 days before them.
DAYS_FOR_ANOMALIES = 15
WEEK = timedelta(days=7)
READINGS_IN_AN_HOUR = 4
# The same part of the time as a complete day: 20 hours of 24.
FEWEST_READINGS_IN_A_WEEK = 7 * 20 * READINGS_IN_AN_HOUR


@dataclass(frozen=True)
class NextDays:
    status: ai.ForecastStatus
    next_day: Decimal | None
    next_7_days: Decimal | None
    next_30_days: Decimal | None


@dataclass(frozen=True)
class SiteForecast:
    days_left: float | None
    spending_egp: NextDays
    use_kwh: NextDays


def site_forecast(session: Session, site: Site, now: datetime) -> SiteForecast:
    return SiteForecast(
        days_left=site_days_left(session, site, now),
        spending_egp=_next_days(_daily_spending(session, site, now), Decimal("0.01")),
        use_kwh=_next_days(_daily_use(session, site, now), Decimal("0.001")),
    )


def site_days_left(session: Session, site: Site, now: datetime) -> float | None:
    last = last_balance(session, site.id)
    if last is None:
        return None
    return ai.days_left(last.balance_egp, _daily_spending(session, site, now))


def site_anomalies(
    session: Session, site: Site, now: datetime, since: datetime
) -> list[ai.Anomaly]:
    """The unusual hours that began at `since` or later, within the last day."""
    found = ai.detect_anomalies(_hourly_use(session, site, now))
    return [
        replace(anomaly, hour_start=anomaly.hour_start.astimezone(UTC))
        for anomaly in found
        if anomaly.hour_start >= since
    ]


def site_recommendations(
    session: Session, site: Site, now: datetime
) -> list[ai.Recommendation]:
    this_week = _comparable_use(session, site, now - WEEK, now)
    week_before = _comparable_use(session, site, now - 2 * WEEK, now - WEEK)
    devices = [
        ai.DeviceUse(
            device.id, device.type, this_week.get(device.id), week_before.get(device.id)
        )
        for device in list_devices(session, site)
        if device.is_active
    ]
    total = sum(kwh_by_device(session, site, now - WEEK, now).values(), Decimal(0))
    days_left = site_days_left(session, site, now)
    return ai.recommend(ai.SiteSummary(days_left, total, devices))


def _next_days(daily: list[ai.DailyValue], step: Decimal) -> NextDays:
    def total(days: int) -> Decimal | None:
        value = ai.forecast(daily, days).value
        return None if value is None else value.quantize(step)

    return NextDays(ai.forecast(daily, 1).status, total(1), total(7), total(30))


def _daily_spending(session: Session, site: Site, now: datetime) -> list[ai.DailyValue]:
    changes = changes_between(session, site.id, *_days_before_today(now))
    return _by_day((change.at, change.spent_egp) for change in changes)


def _daily_use(session: Session, site: Site, now: datetime) -> list[ai.DailyValue]:
    return _by_day(kwh_by_hour(session, site, *_days_before_today(now)))


def _days_before_today(now: datetime) -> tuple[datetime, datetime]:
    today = cairo_time.today(now)
    first = today - timedelta(days=DAYS_FOR_FORECAST)
    return cairo_time.start_of(first), cairo_time.start_of(today)


def _by_day(values: Iterable[tuple[datetime, Decimal]]) -> list[ai.DailyValue]:
    totals: dict[date, Decimal] = defaultdict(Decimal)
    hours: dict[date, set[datetime]] = defaultdict(set)
    for moment, value in values:
        day = cairo_time.today(moment)
        totals[day] += value
        hours[day].add(moment.replace(minute=0, second=0, microsecond=0))
    return [ai.DailyValue(day, totals[day], len(hours[day])) for day in totals]


def _hourly_use(session: Session, site: Site, now: datetime) -> list[ai.HourlyValue]:
    """Complete hours of each device in use, and of the whole site when every one of
    them has a complete hour. So a new device does not look like a rise."""
    first = cairo_time.today(now) - timedelta(days=DAYS_FOR_ANOMALIES)
    hour = func.date_trunc("hour", EnergyReading.period_start)
    query = (
        select(EnergyReading.device_id, hour, func.sum(EnergyReading.kwh))
        .where(*readings_of(site, cairo_time.start_of(first), now))
        .group_by(EnergyReading.device_id, hour)
        .having(func.count() == READINGS_IN_AN_HOUR)
        .order_by(hour, EnergyReading.device_id)
    )
    active = {device.id for device in list_devices(session, site) if device.is_active}
    by_hour: dict[datetime, dict[int, Decimal]] = defaultdict(dict)
    for device_id, start, kwh in session.execute(query):
        if device_id in active:
            by_hour[start.astimezone(cairo_time.CAIRO)][device_id] = kwh

    values = []
    for start, used in by_hour.items():
        values += [ai.HourlyValue(id, start, kwh) for id, kwh in used.items()]
        if used.keys() == active:
            values.append(ai.HourlyValue(None, start, sum(used.values(), Decimal(0))))
    return values


def _comparable_use(
    session: Session, site: Site, start: datetime, end: datetime
) -> dict[int, Decimal]:
    """Of the devices that sent enough readings in that week."""
    query = (
        select(EnergyReading.device_id, func.sum(EnergyReading.kwh))
        .where(*readings_of(site, start, end))
        .group_by(EnergyReading.device_id)
        .having(func.count() >= FEWEST_READINGS_IN_A_WEEK)
    )
    return {device_id: kwh for device_id, kwh in session.execute(query)}
