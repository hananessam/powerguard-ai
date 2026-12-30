from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from places import Floor
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import get_now
from app.main import app
from app.models import EnergyReading

NOW = datetime(2027, 1, 10, 14, 30, tzinfo=UTC)
TWO = [
    {"period_start": "2027-01-10T14:00:00Z", "kwh": 0.31},
    {"period_start": "2027-01-10T14:15:00Z", "kwh": 0.29},
]


@pytest.fixture(autouse=True)
def fixed_time(client: TestClient) -> None:
    app.dependency_overrides[get_now] = lambda: NOW


@pytest.fixture
def floor(floor: Floor, fixed_time: None) -> Floor:
    return floor


def send(client: TestClient, key: str | None, readings: list[dict]):
    headers = {"X-Device-Key": key} if key else {}
    return client.post(
        "/api/v1/readings", json={"readings": readings}, headers=headers
    )


def saved(session: Session) -> list[tuple[datetime, Decimal]]:
    query = select(EnergyReading.period_start, EnergyReading.kwh)
    return [tuple(row) for row in session.execute(query.order_by("period_start"))]


def test_readings_are_saved(
    client: TestClient, session: Session, floor: Floor
) -> None:
    reply = send(client, floor.device_key, TWO)

    assert reply.status_code == 200
    assert reply.json() == {"accepted": 2, "duplicates": 0}
    assert saved(session) == [
        (NOW - timedelta(minutes=30), Decimal("0.310")),
        (NOW - timedelta(minutes=15), Decimal("0.290")),
    ]


def test_the_first_value_of_a_period_stays(
    client: TestClient, session: Session, floor: Floor
) -> None:
    send(client, floor.device_key, TWO[:1])
    again = [TWO[0] | {"kwh": 5}, TWO[1], TWO[1] | {"kwh": 6}]

    reply = send(client, floor.device_key, again)
    assert reply.json() == {"accepted": 1, "duplicates": 2}
    assert [kwh for _, kwh in saved(session)] == [Decimal("0.310"), Decimal("0.290")]


def test_a_wrong_key_is_refused(client: TestClient, floor: Floor) -> None:
    for key in (None, "wrong"):
        assert send(client, key, TWO).status_code == 401


def test_a_replaced_key_and_a_switched_off_device_are_refused(
    client: TestClient, sara: TestClient, floor: Floor
) -> None:
    new_key = sara.post(f"devices/{floor.device}/new-key").json()["device_key"]
    assert send(client, floor.device_key, TWO).status_code == 401
    assert send(client, new_key, TWO).status_code == 200

    sara.delete(f"devices/{floor.device}")
    assert send(client, new_key, TWO).status_code == 401


@pytest.mark.parametrize(
    "bad",
    [
        {"period_start": "2027-01-10T14:30:00Z"},  # still running
        {"period_start": "2027-01-11T14:00:00Z"},  # future
        {"period_start": "2027-01-10T14:01:00Z"},  # not a quarter hour
        {"period_start": "2027-01-10T14:00:00"},  # no time zone
        {"period_start": "0001-01-01T00:00:00+14:00"},
        {"kwh": -0.1},
        {"kwh": 10.001},
        {"kwh": None},
    ],
)
def test_one_bad_reading_refuses_the_whole_request(
    client: TestClient, session: Session, floor: Floor, bad: dict
) -> None:
    reply = send(client, floor.device_key, [TWO[0], TWO[1] | bad])

    assert reply.status_code == 422
    assert saved(session) == []


def test_at_most_100_readings_in_one_request(client: TestClient, floor: Floor) -> None:
    periods = [NOW - timedelta(minutes=15 * n) for n in range(1, 102)]
    readings = [{"period_start": p.isoformat(), "kwh": 0.1} for p in periods]

    assert send(client, floor.device_key, readings).status_code == 422
    assert send(client, floor.device_key, []).status_code == 422
    assert send(client, floor.device_key, readings[:100]).json()["accepted"] == 100


def test_other_time_zones_and_long_decimals_are_accepted(
    client: TestClient, session: Session, floor: Floor
) -> None:
    cairo = datetime(2027, 1, 10, 16, 0, tzinfo=timezone(timedelta(hours=2)))
    send(
        client,
        floor.device_key,
        [{"period_start": cairo.isoformat(), "kwh": 0.310000002}],
    )

    assert saved(session) == [(NOW - timedelta(minutes=30), Decimal("0.310"))]
