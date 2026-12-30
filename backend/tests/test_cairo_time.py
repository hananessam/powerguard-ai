from datetime import UTC, date, datetime, timedelta

from app.services.cairo_time import (
    first_day_of_next_month,
    first_day_of_week,
    start_of,
    today,
)


def test_a_day_starts_at_midnight_in_cairo() -> None:
    assert start_of(date(2027, 1, 10)) == datetime(2027, 1, 9, 22, 0, tzinfo=UTC)
    assert start_of(date(2027, 7, 10)) == datetime(2027, 7, 9, 21, 0, tzinfo=UTC)


def test_today_changes_at_midnight_in_cairo() -> None:
    midnight = datetime(2027, 1, 9, 22, 0, tzinfo=UTC)

    assert today(midnight - timedelta(seconds=1)) == date(2027, 1, 9)
    assert today(midnight) == date(2027, 1, 10)


def test_days_of_23_and_25_hours_when_the_clock_changes() -> None:
    def hours(day: date) -> float:
        return (start_of(day + timedelta(days=1)) - start_of(day)) / timedelta(hours=1)

    assert hours(date(2026, 4, 24)) == 23
    assert hours(date(2026, 10, 29)) == 25


def test_a_week_starts_on_saturday() -> None:
    saturday = date(2027, 1, 9)
    for number in range(7):
        assert first_day_of_week(saturday + timedelta(days=number)) == saturday
    assert first_day_of_week(saturday - timedelta(days=1)) == date(2027, 1, 2)


def test_the_next_month() -> None:
    assert first_day_of_next_month(date(2027, 1, 31)) == date(2027, 2, 1)
    assert first_day_of_next_month(date(2027, 12, 1)) == date(2028, 1, 1)
