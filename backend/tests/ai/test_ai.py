"""These use plain data only. They run without a database:

uv run pytest tests/ai
"""

import subprocess
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.ai import (
    DailyValue,
    DeviceUse,
    HourlyValue,
    SiteSummary,
    days_left,
    detect_anomalies,
    forecast,
    recommend,
)

NOW = datetime(2027, 1, 20, 16, 0, tzinfo=ZoneInfo("Africa/Cairo"))


def test_the_module_needs_no_database_and_no_web_code() -> None:
    code = (
        "import sys, app.ai;"
        "print({'sqlalchemy', 'fastapi', 'pydantic'} & set(sys.modules))"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True
    )
    assert result.stdout.strip() == "set()", result.stderr


# Forecast and days left


def days(*values: str, hours: int = 24) -> list[DailyValue]:
    first = date(2027, 1, 1)
    return [
        DailyValue(first + timedelta(days=n), Decimal(value), hours)
        for n, value in enumerate(values)
    ]


def test_a_forecast_is_the_daily_average_times_the_days() -> None:
    result = forecast(days("20", "25", "30"), 7)
    assert (result.status, result.value) == ("ok", 175)


def test_a_forecast_uses_the_last_14_days_in_any_order() -> None:
    daily = days("1000", *["10"] * 14)
    assert forecast(daily[::-1], 1).value == 10


def test_a_day_with_missing_hours_is_left_out() -> None:
    late = DailyValue(date(2027, 2, 1), Decimal(1), hours_with_data=19)
    almost = DailyValue(date(2027, 2, 2), Decimal(10), hours_with_data=20)

    assert forecast([*days("10", "10"), late], 1).status == "not_enough_data"
    assert forecast([*days("10", "10"), late, almost], 1).value == 10


def test_too_few_days_give_no_number() -> None:
    result = forecast(days("10", "10"), 1)
    assert (result.status, result.value) == ("not_enough_data", None)
    assert days_left(Decimal(100), days("10", "10")) is None
    assert days_left(Decimal(100), []) is None


def test_days_left_uses_the_last_7_days() -> None:
    assert days_left(Decimal("148.25"), days("900", *["25"] * 7)) == 5.9
    assert days_left(Decimal(0), days("25", "25", "25")) == 0


def test_zero_spending_gives_no_days_left() -> None:
    assert days_left(Decimal(100), days("0", "0", "0")) is None
    assert forecast(days("0", "0", "0"), 30).value == 0


# Unusual use


def past(*values: str, device: int | None = 7) -> list[HourlyValue]:
    """The same hour on the days before NOW: the last value is yesterday's."""
    return [
        HourlyValue(device, NOW - timedelta(days=n), Decimal(value))
        for n, value in zip(range(len(values), 0, -1), values, strict=True)
    ]


def with_now(history: list[HourlyValue], kwh: str) -> list[HourlyValue]:
    return [*history, HourlyValue(7, NOW, Decimal(kwh))]


USUAL = ["2.8", "3.0", "3.2", "3.0", "2.9", "3.1", "3.0"]


def test_the_case_from_our_idea_is_found() -> None:
    [found] = detect_anomalies(with_now(past(*USUAL), "7"))

    assert (found.device_id, found.hour_start) == (7, NOW)
    assert (found.kwh, found.usual_kwh) == (7, 3)


def test_normal_use_is_not_unusual() -> None:
    assert detect_anomalies(with_now(past(*USUAL), "3.3")) == []


def test_at_least_7_past_values_are_needed() -> None:
    assert detect_anomalies(with_now(past(*USUAL[1:]), "7")) == []


def test_a_missing_hour_is_skipped() -> None:
    history = past("3", *USUAL)
    del history[3]
    assert len(detect_anomalies(with_now(history, "7"))) == 1


def test_all_three_limits_must_be_passed() -> None:
    # Not over 1.5 times the average.
    assert detect_anomalies(with_now(past(*["3"] * 7), "4.5")) == []
    # Use that often jumps: 7 is over 1.5 times, but within 2 deviations.
    assert detect_anomalies(with_now(past(*["1", "7"] * 4), "7")) == []
    # Three times the average, but only 0.19 kWh more.
    assert detect_anomalies(with_now(past(*["0.1"] * 7), "0.29")) == []
    assert len(detect_anomalies(with_now(past(*["0.1"] * 7), "0.3"))) == 1


def test_only_the_same_hour_device_and_last_14_days_are_compared() -> None:
    other_hour = [
        HourlyValue(7, v.hour_start - timedelta(hours=1), v.kwh) for v in past(*USUAL)
    ]
    too_old = [
        HourlyValue(7, v.hour_start - timedelta(days=14), v.kwh) for v in past(*USUAL)
    ]
    for history in (other_hour, too_old, past(*USUAL, device=8)):
        assert detect_anomalies(with_now(history, "7")) == []


def test_the_whole_site_is_checked_too() -> None:
    values = [*past(*USUAL, device=None), HourlyValue(None, NOW, Decimal(7))]
    assert [a.device_id for a in detect_anomalies(values)] == [None]


# Advice


def use(id: int, type: str, last: str | None, before: str | None = None) -> DeviceUse:
    last_kwh, before_kwh = (None if v is None else Decimal(v) for v in (last, before))
    return DeviceUse(id, type, last_kwh, before_kwh)


def advice(*devices: DeviceUse, left: float | None = None, total: str = "100") -> list:
    summary = SiteSummary(left, Decimal(total), list(devices))
    return [(item.code, item.data) for item in recommend(summary)]


@pytest.mark.parametrize(("left", "count"), [(3.0, 1), (0.0, 1), (3.1, 0), (None, 0)])
def test_recharge_soon(left: float | None, count: int) -> None:
    assert advice(left=left) == [("recharge_soon", {"days_left": left})] * count


def test_the_top_consumer_has_its_own_advice_for_an_ac() -> None:
    lights = use(2, "lighting", "48")
    assert advice(use(1, "fridge", "52"), lights) == [
        ("top_consumer", {"device_id": 1, "percent": 52.0})
    ]
    assert advice(use(1, "ac", "52"), lights) == [
        ("reduce_ac_hours", {"device_id": 1, "percent": 52.0})
    ]


def test_no_top_consumer_at_40_percent_or_with_one_device() -> None:
    assert advice(use(1, "ac", "40"), use(2, "fridge", "30")) == []
    assert advice(use(1, "ac", "100")) == []


def test_a_device_that_uses_at_least_25_percent_more() -> None:
    assert advice(use(1, "fridge", "10", "8")) == [
        ("device_use_rising", {"device_id": 1, "percent": 25.0})
    ]
    for last, before in (("9.9", "8"), ("10", None), (None, "8"), ("10", "0")):
        assert advice(use(1, "fridge", last, before)) == []


def test_a_site_with_no_data_gets_no_advice() -> None:
    assert advice(total="0") == []
    assert advice(use(1, "ac", None), use(2, "ac", "0"), total="0") == []
