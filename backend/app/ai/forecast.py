from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

FORECAST_FROM_DAYS = 14
DAYS_LEFT_FROM_DAYS = 7
FEWEST_DAYS = 3
HOURS_IN_A_COMPLETE_DAY = 20


@dataclass(frozen=True)
class DailyValue:
    """EGP or kWh of one day that has ended. Never pass today."""

    day: date
    value: Decimal
    hours_with_data: int


class ForecastStatus(StrEnum):
    OK = "ok"
    NOT_ENOUGH_DATA = "not_enough_data"


@dataclass(frozen=True)
class Forecast:
    """The total of the next days, or `None` without enough data."""

    status: ForecastStatus
    value: Decimal | None


def forecast(daily: list[DailyValue], days: int) -> Forecast:
    average = _daily_average(daily, FORECAST_FROM_DAYS)
    if average is None:
        return Forecast(ForecastStatus.NOT_ENOUGH_DATA, None)
    return Forecast(ForecastStatus.OK, average * days)


def days_left(balance_egp: Decimal, daily_spending: list[DailyValue]) -> float | None:
    average = _daily_average(daily_spending, DAYS_LEFT_FROM_DAYS)
    if not average:
        return None
    return round(float(balance_egp / average), 1)


def _daily_average(daily: list[DailyValue], most_days: int) -> Decimal | None:
    """Of the last complete days: a day with many hours missing looks too low."""
    complete = [d for d in daily if d.hours_with_data >= HOURS_IN_A_COMPLETE_DAY]
    last = sorted(complete, key=lambda d: d.day)[-most_days:]
    if len(last) < FEWEST_DAYS:
        return None
    return sum((d.value for d in last), Decimal(0)) / len(last)
