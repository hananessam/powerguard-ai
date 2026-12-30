"""What the backend prepares for the AI module, and the endpoints."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from places import Floor, add_device, add_site
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import get_now
from app.main import app
from app.models import BalanceReading, EnergyReading, Meter

NOW = datetime(2027, 1, 20, 14, 0, tzinfo=UTC)
MIDNIGHT = datetime(2027, 1, 19, 22, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
QUARTER = timedelta(minutes=15)


@pytest.fixture(autouse=True)
def fixed_time(client: TestClient) -> None:
    app.dependency_overrides[get_now] = lambda: NOW


def use(session: Session, device: int, start: datetime, kwh: str, count: int) -> None:
    """The same kWh in `count` periods from `start`."""
    session.add_all(
        EnergyReading(
            device_id=device, period_start=start + QUARTER * n, kwh=Decimal(kwh)
        )
        for n in range(count)
    )
    session.commit()


def get(person: TestClient, floor: Floor, path: str) -> dict:
    reply = person.get(f"sites/{floor.site}/{path}")
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_a_site_with_no_data(sara: TestClient) -> None:
    site = add_site(sara)
    nothing = {
        "status": "not_enough_data",
        "next_day": None,
        "next_7_days": None,
        "next_30_days": None,
    }
    assert sara.get(f"sites/{site}/forecast").json() == {
        "days_left": None,
        "spending_egp": nothing,
        "use_kwh": nothing,
    }
    assert sara.get(f"sites/{site}/anomalies").json() == {"items": []}
    assert sara.get(f"sites/{site}/recommendations").json() == {"items": []}


def test_the_forecast_leaves_today_out(
    sara: TestClient, session: Session, floor: Floor
) -> None:
    # 24 EGP a day for 3 days, 1 each hour, then 10 EGP in one hour today.
    meter_id = session.scalars(select(Meter.id)).one()
    first = MIDNIGHT - 3 * DAY - HOUR
    egp = [Decimal(200 - n) for n in range(73)] + [Decimal(118)]
    session.add_all(
        BalanceReading(meter_id=meter_id, read_at=first + HOUR * n, balance_egp=value)
        for n, value in enumerate(egp)
    )
    # 9.6 kWh a day for only 2 whole days, and a lot today.
    use(session, floor.device, MIDNIGHT - 2 * DAY, "0.1", 2 * 96)
    use(session, floor.device, MIDNIGHT, "5", 40)

    forecast = get(sara, floor, "forecast")
    assert forecast["spending_egp"] == {
        "status": "ok",
        "next_day": 24.0,
        "next_7_days": 168.0,
        "next_30_days": 720.0,
    }
    assert forecast["days_left"] == 4.9  # 118 / 24
    assert forecast["use_kwh"]["status"] == "not_enough_data"
    assert get(sara, floor, "dashboard")["days_left"] == 4.9


def test_unusual_use_of_a_device_and_of_the_site(
    sara: TestClient, session: Session, floor: Floor
) -> None:
    hour = NOW - 2 * HOUR
    for days in range(1, 9):
        use(session, floor.device, hour - DAY * days, "0.75", 4)
    use(session, floor.device, hour, "1.75", 4)

    unusual = {"hour_start": "2027-01-20T12:00:00Z", "kwh": 7.0, "usual_kwh": 3.0}
    assert get(sara, floor, "anomalies")["items"] == [
        {"device_id": floor.device} | unusual,
        {"device_id": None} | unusual,
    ]


def test_an_hour_with_a_missing_reading_is_not_checked(
    sara: TestClient, session: Session, floor: Floor
) -> None:
    hour = NOW - 2 * HOUR
    for days in range(1, 9):
        use(session, floor.device, hour - DAY * days, "0.75", 4)
    use(session, floor.device, hour, "5", 3)

    assert get(sara, floor, "anomalies")["items"] == []


def test_a_new_device_does_not_look_like_a_rise_of_the_site(
    sara: TestClient, session: Session, floor: Floor
) -> None:
    hour = NOW - 2 * HOUR
    for days in range(9):
        use(session, floor.device, hour - DAY * days, "0.75", 4)
    new = add_device(sara, floor.site, floor.room_2)["id"]
    use(session, new, hour, "5", 4)

    assert get(sara, floor, "anomalies")["items"] == []


def test_only_the_last_24_hours_are_reported(
    sara: TestClient, session: Session, floor: Floor
) -> None:
    hour = NOW - 25 * HOUR
    for days in range(1, 9):
        use(session, floor.device, hour - DAY * days, "0.75", 4)
    use(session, floor.device, hour, "1.75", 4)

    assert get(sara, floor, "anomalies")["items"] == []


def test_recommendations(sara: TestClient, session: Session, floor: Floor) -> None:
    second = add_device(sara, floor.site, floor.room_2)["id"]
    week = 7 * 96
    use(session, floor.device, NOW - 14 * DAY, "0.2", week)
    use(session, floor.device, NOW - 7 * DAY, "0.3", week)
    # Began in the middle of the week before: it did not use more, it was new.
    use(session, second, NOW - 10 * DAY, "0.1", 3 * 96 + week)

    assert get(sara, floor, "recommendations")["items"] == [
        {"code": "reduce_ac_hours", "data": {"device_id": floor.device, "percent": 75}},
        {
            "code": "device_use_rising",
            "data": {"device_id": floor.device, "percent": 50},
        },
    ]


def test_another_person_sees_no_insights(omar: TestClient, floor: Floor) -> None:
    for path in ("forecast", "anomalies", "recommendations"):
        assert omar.get(f"sites/{floor.site}/{path}").status_code == 404
