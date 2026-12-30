from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from statistics import mean, stdev

PAST_DAYS = 14
FEWEST_PAST_VALUES = 7
TIMES_AVERAGE = Decimal("1.5")
DEVIATIONS = 2
LEAST_RISE_KWH = Decimal("0.2")


@dataclass(frozen=True)
class HourlyValue:
    """The use of one hour that has all its readings: leave out any other hour.

    `hour_start` is in local time, because people's habits follow it.
    `device_id` is `None` for the whole site."""

    device_id: int | None
    hour_start: datetime
    kwh: Decimal


@dataclass(frozen=True)
class Anomaly:
    device_id: int | None
    hour_start: datetime
    kwh: Decimal
    usual_kwh: Decimal


def detect_anomalies(hourly: list[HourlyValue]) -> list[Anomaly]:
    """Compares each hour with the same hour of the day in the 14 days before it."""
    same_hour: dict[tuple[int | None, int], list[HourlyValue]] = defaultdict(list)
    for value in hourly:
        same_hour[value.device_id, value.hour_start.hour].append(value)

    found = []
    for value in hourly:
        past = [
            other.kwh
            for other in same_hour[value.device_id, value.hour_start.hour]
            if 1
            <= (value.hour_start.date() - other.hour_start.date()).days
            <= PAST_DAYS
        ]
        if len(past) >= FEWEST_PAST_VALUES and _is_unusual(value.kwh, past):
            usual = mean(past).quantize(Decimal("0.001"))
            found.append(Anomaly(value.device_id, value.hour_start, value.kwh, usual))
    return found


def _is_unusual(kwh: Decimal, past: list[Decimal]) -> bool:
    average = mean(past)
    return (
        kwh > average * TIMES_AVERAGE
        and kwh > average + DEVIATIONS * stdev(past)
        and kwh - average >= LEAST_RISE_KWH
    )
