from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.meter import Meter, to_piastres

# 00:00 in Cairo, which is UTC+2 in January.
MIDNIGHT = datetime(2027, 1, 9, 22, 0, tzinfo=UTC)
DAY = timedelta(hours=24)


def meter(balance: str = "200", daily: str = "25", name: str = "SIM-001") -> Meter:
    return Meter(name, Decimal(balance), Decimal(daily), MIDNIGHT)


def spent(meter: Meter, start_hour: int, end_hour: int) -> Decimal:
    start, end = (MIDNIGHT + timedelta(hours=h) for h in (start_hour, end_hour))
    return meter.balance_at(start) - meter.balance_at(end)


@pytest.mark.parametrize("name", ["SIM-001", "SIM-002", "another"])
@pytest.mark.parametrize("start", [0, 7, 19.5])
def test_a_day_spends_about_the_daily_amount(name: str, start: float) -> None:
    from_start = Meter(
        name, Decimal(200), Decimal(25), MIDNIGHT + timedelta(hours=start)
    )
    fall = 200 - from_start.balance_at(from_start.saved_at + DAY)

    assert Decimal("22.5") <= fall <= Decimal("27.5")


def test_every_hour_is_within_ten_percent_and_the_evening_is_double() -> None:
    # 25 EGP over 30 parts: one part in a normal hour, two in the evening.
    part = Decimal(25) / 30
    hours = [spent(meter(), hour, hour + 1) for hour in range(24)]

    for hour, amount in enumerate(hours):
        usual = part * 2 if hour >= 18 else part
        assert usual * Decimal("0.9") <= amount <= usual * Decimal("1.1")
    assert len(set(hours)) == 24


def test_the_same_moment_gives_the_same_balance() -> None:
    later = MIDNIGHT + timedelta(hours=9, minutes=17)

    assert meter().balance_at(later) == meter().balance_at(later)
    assert meter().balance_at(later) != meter(name="SIM-002").balance_at(later)


def test_the_balance_stops_at_zero() -> None:
    low = meter(balance="10")

    assert low.balance_at(MIDNIGHT + DAY) == 0
    assert low.balance_at(MIDNIGHT + 400 * DAY) == 0


def test_a_recharge_adds_exactly_the_amount() -> None:
    now = MIDNIGHT + timedelta(hours=9, minutes=17)
    before = to_piastres(meter().balance_at(now))
    after = to_piastres(meter().recharged(Decimal("100.10"), now).balance_at(now))

    assert after - before == Decimal("100.10")


def test_a_recharge_from_zero_does_not_pay_for_the_time_without_balance() -> None:
    now = MIDNIGHT + 10 * DAY

    assert meter(balance="10").recharged(Decimal(50), now).balance_at(now) == 50


def test_saving_does_not_change_what_comes_later() -> None:
    middle, end = MIDNIGHT + timedelta(hours=9, minutes=17), MIDNIGHT + DAY
    saved = meter().with_daily_spend(Decimal(25), middle)

    difference = saved.balance_at(end) - meter().balance_at(end)
    assert abs(difference) < Decimal("1e-15")


def test_a_new_daily_spend_counts_only_from_now() -> None:
    now = MIDNIGHT + timedelta(hours=9)
    faster = meter().with_daily_spend(Decimal(60), now)

    assert faster.balance_at(now) == meter().balance_at(now)
    hour = timedelta(hours=1)
    ratio = (faster.balance_at(now) - faster.balance_at(now + hour)) / spent(
        meter(), 9, 10
    )
    assert ratio == pytest.approx(Decimal("2.4"))
