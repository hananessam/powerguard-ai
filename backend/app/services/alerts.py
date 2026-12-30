"""Decides when to warn a person, without repeating the same alert."""

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import ai
from app.models import (
    BalanceReading,
    Meter,
    Notification,
    NotificationType,
    Site,
)
from app.services import cairo_time
from app.services.balances import changes_between, last_balance
from app.services.insights import site_anomalies, site_days_left
from app.services.meters import meter_of

RUNNING_OUT_DAYS = 2
HOUR = timedelta(hours=1)
MOMENT = timedelta(microseconds=1)


def alert_about_balance(session: Session, site: Site) -> None:
    """Call it after a new balance is saved."""
    meter = meter_of(session, site.id)
    last = last_balance(session, site.id)
    if meter is None or last is None:
        return
    balance = {"balance_egp": float(last.balance_egp)}
    if last.balance_egp < meter.low_balance_egp:
        _add_once_until_recharge(
            session, meter, NotificationType.LOW_BALANCE, balance, last.read_at
        )
    days_left = site_days_left(session, site, last.read_at)
    if days_left is not None and days_left <= RUNNING_OUT_DAYS:
        _add_once_until_recharge(
            session,
            meter,
            NotificationType.RUNNING_OUT_SOON,
            {"days_left": days_left} | balance,
            last.read_at,
        )
    session.commit()


def alert_about_unusual_use(session: Session, site: Site, now: datetime) -> None:
    """Checks the hour that just ended."""
    this_hour = now.replace(minute=0, second=0, microsecond=0)
    found = [
        anomaly
        for anomaly in site_anomalies(session, site, now, since=this_hour - HOUR)
        if anomaly.hour_start < this_hour
    ]
    # The device already explains why the whole site used more.
    of_devices = [anomaly for anomaly in found if anomaly.device_id is not None]
    for anomaly in of_devices or found:
        _add_once_a_day(session, site, anomaly, now)
    session.commit()


def _add_once_until_recharge(
    session: Session,
    meter: Meter,
    type: NotificationType,
    data: dict[str, float | str],
    read_at: datetime,
) -> None:
    """Its time is the time of the reading, so that it can be compared with the time
    of a recharge even when the meter's clock is not exact."""
    last_sent = session.scalar(
        select(func.max(Notification.created_at)).where(
            Notification.site_id == meter.site_id, Notification.type == type
        )
    )
    if last_sent is None or _is_a_new_start(session, meter, last_sent, read_at):
        session.add(
            Notification(
                site_id=meter.site_id, type=type, data=data, created_at=read_at
            )
        )


def _is_a_new_start(
    session: Session, meter: Meter, since: datetime, until: datetime
) -> bool:
    """True after a recharge, and for a meter that was connected later."""
    first_reading = session.scalar(
        select(func.min(BalanceReading.read_at)).where(
            BalanceReading.meter_id == meter.id
        )
    )
    if first_reading > since:
        return True
    changes = changes_between(session, meter.site_id, since + MOMENT, until + MOMENT)
    return any(change.recharged_egp > 0 for change in changes)


def _add_once_a_day(
    session: Session, site: Site, anomaly: ai.Anomaly, now: datetime
) -> None:
    today = cairo_time.start_of(cairo_time.today(now))
    sent_today = session.scalar(
        select(Notification.id)
        .where(
            Notification.site_id == site.id,
            Notification.device_id.is_not_distinct_from(anomaly.device_id),
            Notification.type == NotificationType.UNUSUAL_USE,
            Notification.created_at >= today,
        )
        .limit(1)
    )
    if sent_today:
        return
    data = {
        "hour_start": f"{anomaly.hour_start:%Y-%m-%dT%H:%M:%SZ}",
        "kwh": float(anomaly.kwh),
        "usual_kwh": float(anomaly.usual_kwh),
    }
    session.add(
        Notification(
            site_id=site.id,
            device_id=anomaly.device_id,
            type=NotificationType.UNUSUAL_USE,
            data=data,
            created_at=now,
        )
    )
