from datetime import UTC, datetime, timedelta

from fake_sensors import periods_between, quarter_hour
from load_profiles import PROFILES, kwh_for

from app.models import DeviceType

START = datetime(2027, 1, 10, 14, 0, tzinfo=UTC)


def test_every_device_type_has_a_profile_the_endpoint_accepts() -> None:
    assert set(PROFILES) == set(DeviceType)
    for device_type in PROFILES:
        for hour in range(24):
            period = START + timedelta(hours=hour)
            assert 0 <= kwh_for(device_type, "seed", period) <= 10


def test_the_same_period_has_the_same_use() -> None:
    assert kwh_for("ac", "a", START) == kwh_for("ac", "a", START)
    assert kwh_for("ac", "a", START) != kwh_for("ac", "b", START)


def test_only_periods_that_have_ended_are_sent() -> None:
    now = START + timedelta(minutes=44, seconds=59)

    assert quarter_hour(now) == START + timedelta(minutes=30)
    assert periods_between(START, now) == [START, START + timedelta(minutes=15)]
