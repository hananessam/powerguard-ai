"""Small examples that were worked out by hand."""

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

# Sunday 10 January 2027, 16:00 in Cairo. The day began at 22:00 UTC on the 9th,
# the week on Saturday the 9th, and the month at 22:00 UTC on 31 December.
NOW = datetime(2027, 1, 10, 14, 0, tzinfo=UTC)
MIDNIGHT = datetime(2027, 1, 9, 22, 0, tzinfo=UTC)
SATURDAY = MIDNIGHT - timedelta(days=1)
MONTH = datetime(2026, 12, 31, 22, 0, tzinfo=UTC)
QUARTER = timedelta(minutes=15)


@pytest.fixture(autouse=True)
def fixed_time(client: TestClient) -> None:
    app.dependency_overrides[get_now] = lambda: NOW


@pytest.fixture
def second_device(sara: TestClient, floor: Floor) -> int:
    """In Room 2."""
    return add_device(sara, floor.site, floor.room_2)["id"]


def use(session: Session, device: int, *readings: tuple[datetime, str]) -> None:
    session.add_all(
        EnergyReading(device_id=device, period_start=at, kwh=Decimal(kwh))
        for at, kwh in readings
    )
    session.commit()


def balance(session: Session, *readings: tuple[datetime, str]) -> None:
    meter_id = session.scalars(select(Meter.id)).one()
    session.add_all(
        BalanceReading(meter_id=meter_id, read_at=at, balance_egp=Decimal(egp))
        for at, egp in readings
    )
    session.commit()


def get(person: TestClient, floor: Floor, path: str, **params: str) -> dict:
    reply = person.get(f"sites/{floor.site}/{path}", params=params)
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_the_dashboard(sara: TestClient, session: Session, floor: Floor) -> None:
    balance(
        session,
        (MONTH - QUARTER, "100"),
        (MONTH, "99"),  # month: 1
        (SATURDAY, "89"),  # month: 10, and it is in the week
        (MIDNIGHT - QUARTER, "84"),  # week: 5
        (MIDNIGHT, "82"),  # today: 2
        (NOW - timedelta(hours=2), "182"),  # a recharge is not spending
        (NOW - timedelta(hours=1), "178.50"),  # today: 3.50
    )
    use(
        session,
        floor.device,
        (MONTH - QUARTER, "9"),  # last month
        (MONTH, "1"),
        (SATURDAY - QUARTER, "2"),
        (SATURDAY, "0.5"),
        (MIDNIGHT - QUARTER, "0.25"),
        (MIDNIGHT, "0.125"),
    )

    assert get(sara, floor, "dashboard") == {
        "balance": {
            "egp": 178.5,
            "read_at": "2027-01-10T13:00:00Z",
            "is_stale": False,
        },
        "days_left": None,
        "spending_egp": {"today": 5.5, "week": 20.5, "month": 21.5},
        "use_kwh": {"today": 0.125, "week": 0.875, "month": 3.875},
        "unread_notifications": 0,
    }


def test_a_balance_over_an_hour_old_is_stale(
    sara: TestClient, session: Session, floor: Floor
) -> None:
    balance(session, (NOW - timedelta(hours=1, seconds=1), "50"))

    dashboard = get(sara, floor, "dashboard")
    assert dashboard["balance"]["is_stale"] is True
    # One reading alone does not say what was spent.
    assert dashboard["spending_egp"] == {"today": None, "week": None, "month": None}


def test_a_site_with_no_meter_and_no_sensors(sara: TestClient) -> None:
    site = add_site(sara, "Empty")
    dates = {"from": "2027-01-10", "to": "2027-01-10"}

    def reply(path: str, **params: str) -> dict:
        response = sara.get(f"sites/{site}/{path}", params=params)
        assert response.status_code == 200
        return response.json()

    assert reply("dashboard") == {
        "balance": None,
        "days_left": None,
        "spending_egp": None,
        "use_kwh": None,
        "unread_notifications": 0,
    }
    [point] = reply("usage", group_by="day", **dates)["points"]
    assert (point["kwh"], point["spending_egp"]) == (None, None)
    assert reply("usage/breakdown", by="space", **dates) == {"items": []}
    assert reply("room-costs", month="2027-01") == {
        "month": "2027-01",
        "is_final": False,
        "total_kwh": None,
        "total_egp": None,
        "rooms": [],
    }


def test_usage_by_day_splits_at_midnight_and_shows_gaps(
    sara: TestClient, session: Session, floor: Floor
) -> None:
    balance(session, (SATURDAY, "50"), (MIDNIGHT - QUARTER, "48"), (MIDNIGHT, "47"))
    use(session, floor.device, (MIDNIGHT - QUARTER, "0.3"), (MIDNIGHT, "0.4"))

    dates = {"from": "2027-01-09", "to": "2027-01-11"}
    assert get(sara, floor, "usage", group_by="day", **dates)["points"] == [
        {"start": "2027-01-08T22:00:00Z", "kwh": 0.3, "spending_egp": 2.0},
        {"start": "2027-01-09T22:00:00Z", "kwh": 0.4, "spending_egp": 1.0},
        {"start": "2027-01-10T22:00:00Z", "kwh": None, "spending_egp": None},
    ]


def test_usage_by_hour(sara: TestClient, session: Session, floor: Floor) -> None:
    hour = MIDNIGHT + timedelta(hours=3)
    use(session, floor.device, (hour, "0.1"), (hour + 3 * QUARTER, "0.2"))

    dates = {"from": "2027-01-10", "to": "2027-01-10"}
    points = get(sara, floor, "usage", group_by="hour", **dates)["points"]
    assert len(points) == 24
    assert [n for n, point in enumerate(points) if point["kwh"] is not None] == [3]
    assert points[3]["kwh"] == 0.3


def test_usage_on_the_days_the_clock_changes(sara: TestClient, floor: Floor) -> None:
    for day, hours in (("2026-04-24", 23), ("2026-10-29", 25)):
        dates = {"from": day, "to": day}
        points = get(sara, floor, "usage", group_by="hour", **dates)["points"]
        assert len({point["start"] for point in points}) == hours


@pytest.mark.parametrize(
    ("path", "params", "status"),
    [
        ("usage", {"group_by": "day", "to": "2027-04-02"}, 200),  # 92 days
        ("usage", {"group_by": "day", "to": "2027-04-03"}, 422),
        ("usage", {"group_by": "hour", "to": "2027-01-07"}, 200),  # 7 days
        ("usage", {"group_by": "hour", "to": "2027-01-08"}, 422),
        ("usage", {"group_by": "day", "to": "2026-12-31"}, 422),
        ("usage", {"group_by": "day", "to": "9999-12-31"}, 422),
        ("usage/breakdown", {"by": "device", "to": "2027-04-03"}, 422),
        ("usage/breakdown", {"by": "site", "to": "2027-01-02"}, 422),
        ("room-costs", {"month": "2027-13"}, 422),
    ],
)
def test_the_limits_of_the_dates(
    sara: TestClient, floor: Floor, path: str, params: dict, status: int
) -> None:
    reply = sara.get(
        f"sites/{floor.site}/{path}", params={"from": "2027-01-01"} | params
    )
    assert reply.status_code == status


def test_a_space_includes_everything_inside_it(
    sara: TestClient, session: Session, floor: Floor, second_device: int
) -> None:
    corridor = add_device(sara, floor.site, floor.floor)["id"]
    use(session, floor.device, (MIDNIGHT, "3"))
    use(session, second_device, (MIDNIGHT, "1"))
    use(session, corridor, (MIDNIGHT, "4"), (MIDNIGHT - QUARTER, "9"))
    dates = {"from": "2027-01-10", "to": "2027-01-10"}

    def shares(by: str) -> list[tuple]:
        items = get(sara, floor, "usage/breakdown", by=by, **dates)["items"]
        return [(i["id"], i["parent_id"], i["kwh"], i["percent"]) for i in items]

    assert shares("space") == [
        (floor.floor, None, 8.0, 100.0),
        (floor.room_1, floor.floor, 3.0, 37.5),
        (floor.room_2, floor.floor, 1.0, 12.5),
    ]
    assert shares("device") == [
        (floor.device, floor.room_1, 3.0, 37.5),
        (second_device, floor.room_2, 1.0, 12.5),
        (corridor, floor.floor, 4.0, 50.0),
    ]


def test_a_switched_off_device_still_counts_where_it_was_used(
    sara: TestClient, session: Session, floor: Floor, second_device: int
) -> None:
    use(session, floor.device, (MIDNIGHT, "3"))
    for device in (floor.device, second_device):
        sara.delete(f"devices/{device}")

    dates = {"from": "2027-01-10", "to": "2027-01-10"}
    items = get(sara, floor, "usage/breakdown", by="device", **dates)["items"]
    assert [(item["id"], item["kwh"]) for item in items] == [(floor.device, 3.0)]


def test_room_costs(
    sara: TestClient, session: Session, floor: Floor, second_device: int
) -> None:
    corridor = add_device(sara, floor.site, floor.floor)["id"]
    quiet = sara.post(
        f"sites/{floor.site}/spaces", json={"name": "Room 3", "kind": "room"}
    ).json()["id"]
    # 150 kWh in the rooms cost 200 EGP: room 1 used 100 of them and room 2 used 50.
    use(session, floor.device, *((MONTH + QUARTER * n, "10") for n in range(10)))
    use(session, second_device, *((MONTH + QUARTER * n, "10") for n in range(5)))
    use(session, corridor, (MONTH, "10"))
    use(session, floor.device, (MONTH - QUARTER, "10"))

    assert get(sara, floor, "room-costs", month="2027-01") == {
        "month": "2027-01",
        "is_final": False,
        "total_kwh": 150.0,
        "total_egp": 200.0,
        "rooms": [
            {"space_id": floor.room_1, "name": "Room 1", "kwh": 100.0, "egp": 133.34},
            {"space_id": floor.room_2, "name": "Room 2", "kwh": 50.0, "egp": 66.66},
            {"space_id": quiet, "name": "Room 3", "kwh": None, "egp": None},
        ],
    }
    december = get(sara, floor, "room-costs", month="2026-12")
    assert (december["is_final"], december["total_kwh"]) == (True, 10.0)


def test_another_person_sees_no_reports(omar: TestClient, floor: Floor) -> None:
    dates = "from=2027-01-01&to=2027-01-02"
    for path in (
        "dashboard",
        f"usage?group_by=day&{dates}",
        f"usage/breakdown?by=space&{dates}",
        "room-costs?month=2027-01",
    ):
        assert omar.get(f"sites/{floor.site}/{path}").status_code == 404
