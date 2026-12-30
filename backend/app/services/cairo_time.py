"""Days, weeks and months as people in Cairo see them, given as UTC times.

A day has 23 or 25 hours when the clock changes, so never add 24 hours to get
the next day: ask for the next date instead."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo("Africa/Cairo")
SATURDAY = 5


def start_of(day: date) -> datetime:
    midnight = datetime(day.year, day.month, day.day, tzinfo=CAIRO)
    return midnight.astimezone(UTC)


def today(now: datetime) -> date:
    return now.astimezone(CAIRO).date()


def first_day_of_week(day: date) -> date:
    return day - timedelta(days=(day.weekday() - SATURDAY) % 7)


def first_day_of_month(day: date) -> date:
    return day.replace(day=1)


def first_day_of_next_month(day: date) -> date:
    # The 28th plus 4 days is in the next month, whatever the month.
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1)
