from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from places import Floor, add_device, created
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.jobs.balances import read_all_meters
from app.jobs.unusual_use import check_all_sites
from app.models import BalanceReading, EnergyReading, Meter, Notification
from app.services.meter_client import MeterClient

# 14:20 UTC is 16:20 in Cairo: the hour that just ended began at 13:00 UTC.
NOW = datetime(2027, 1, 20, 14, 20, tzinfo=UTC)
HOUR_START = datetime(2027, 1, 20, 13, 0, tzinfo=UTC)
MIDNIGHT = datetime(2027, 1, 19, 22, 0, tzinfo=UTC)
QUARTER = timedelta(minutes=15)
DAY = timedelta(days=1)


def sent(session: Session) -> list[tuple]:
    query = select(Notification).order_by(Notification.id)
    return [(n.type, n.device_id, n.data) for n in session.scalars(query)]


# Balance


class FakeMeter:
    """Gives each balance in turn, 15 minutes apart, through the real job."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.read_at = NOW

    def reads(self, *balances: float) -> None:
        for balance in balances:
            body = {"balance_egp": balance, "read_at": self.read_at.isoformat()}
            transport = httpx.MockTransport(
                lambda request, body=body: httpx.Response(
                    200, json=body | {"external_id": request.url.path.split("/")[2]}
                )
            )
            read_all_meters(self.session, MeterClient("http://meter", transport))
            self.read_at += QUARTER


@pytest.fixture
def meter(session: Session, floor: Floor) -> FakeMeter:
    return FakeMeter(session)


def low(balance: float) -> tuple:
    return ("low_balance", None, {"balance_egp": balance})


def test_a_falling_balance_gives_one_alert_until_a_recharge(
    session: Session, meter: FakeMeter
) -> None:
    meter.reads(51, 50, 49.5, 48, 47)
    assert sent(session) == [low(49.5)]

    meter.reads(147, 60)
    assert sent(session) == [low(49.5)]

    meter.reads(49, 48)
    assert sent(session) == [low(49.5), low(49)]


def test_a_recharge_that_is_too_small_gives_one_new_alert(
    session: Session, meter: FakeMeter
) -> None:
    meter.reads(20, 19, 30, 29, 28)

    assert sent(session) == [low(20), low(30)]


def test_a_new_meter_starts_again(
    sara: TestClient, session: Session, floor: Floor, meter: FakeMeter
) -> None:
    meter.reads(20, 19)
    sara.delete(f"sites/{floor.site}/meter")
    created(sara.post(f"sites/{floor.site}/meter", json={"external_id": "SIM-002"}))
    meter.reads(18, 17)

    assert sent(session) == [low(20), low(18)]


def test_running_out_soon(session: Session, floor: Floor, meter: FakeMeter) -> None:
    # 48 EGP a day for 3 whole days, in steps of 2 each hour.
    meter_id = session.scalars(select(Meter.id)).one()
    first = MIDNIGHT - 3 * DAY - timedelta(hours=1)
    session.add_all(
        BalanceReading(
            meter_id=meter_id,
            read_at=first + timedelta(hours=n),
            balance_egp=Decimal(300 - 2 * n),
        )
        for n in range(73)
    )
    session.commit()

    meter.reads(110, 99, 97, 96)

    running_out = {"days_left": 2.0, "balance_egp": 97.0}
    assert sent(session) == [("running_out_soon", None, running_out)]


def test_a_failed_alert_does_not_lose_the_balance(
    session: Session, meter: FakeMeter, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: object) -> None:
        raise RuntimeError

    monkeypatch.setattr("app.jobs.balances.alert_about_balance", fail)
    meter.reads(20)

    assert session.scalars(select(BalanceReading.balance_egp)).all() == [20]


# Unusual use


def use(session: Session, device: int, start: datetime, kwh: str) -> None:
    """One hour: the same kWh in each of its 4 periods."""
    session.add_all(
        EnergyReading(
            device_id=device, period_start=start + QUARTER * n, kwh=Decimal(kwh)
        )
        for n in range(4)
    )
    session.commit()


def usual(session: Session, device: int, start: datetime) -> None:
    """3 kWh in this hour on each of the 8 days before."""
    for days in range(1, 9):
        use(session, device, start - DAY * days, "0.75")


def test_an_unusual_hour_is_sent_once_a_day(session: Session, floor: Floor) -> None:
    for hours in (0, 1):
        start = HOUR_START + timedelta(hours=hours)
        usual(session, floor.device, start)
        use(session, floor.device, start, "1.75")

    check_all_sites(session, NOW)
    check_all_sites(session, NOW)
    check_all_sites(session, NOW + timedelta(hours=1))

    # The whole site was unusual too, but the device already explains it.
    data = {"hour_start": "2027-01-20T13:00:00Z", "kwh": 7.0, "usual_kwh": 3.0}
    assert sent(session) == [("unusual_use", floor.device, data)]

    tomorrow = HOUR_START + DAY
    use(session, floor.device, tomorrow, "4")
    check_all_sites(session, NOW + DAY)
    assert len(sent(session)) == 2


def test_the_whole_site_alone_can_be_unusual(
    sara: TestClient, session: Session, floor: Floor
) -> None:
    # Each device once jumped, so its own rise is within what is usual for it.
    second = add_device(sara, floor.site, floor.room_2)["id"]
    for device, jump in ((floor.device, 1), (second, 2)):
        for days in range(1, 9):
            kwh = "1.5" if days == jump else "0.25"
            use(session, device, HOUR_START - DAY * days, kwh)
        use(session, device, HOUR_START, "1")

    check_all_sites(session, NOW)

    [(type, device_id, data)] = sent(session)
    assert (type, device_id, data["kwh"]) == ("unusual_use", None, 8.0)


def test_only_the_hour_that_just_ended_is_checked(
    session: Session, floor: Floor
) -> None:
    earlier = HOUR_START - timedelta(hours=1)
    usual(session, floor.device, earlier)
    use(session, floor.device, earlier, "1.75")

    check_all_sites(session, NOW)

    assert sent(session) == []


# Endpoints


@pytest.fixture
def three(session: Session, floor: Floor) -> list[int]:
    """The ids of three notifications of Sara, the oldest first."""
    rows = [
        Notification(site_id=floor.site, type="low_balance", data={"balance_egp": n})
        for n in (45, 40, 35)
    ]
    for row in rows:
        session.add(row)
        session.flush()
    session.commit()
    return [row.id for row in rows]


def ids(person: TestClient, **params: object) -> list[int]:
    reply = person.get("notifications", params=params)
    assert reply.status_code == 200
    return [item["id"] for item in reply.json()["items"]]


def test_the_list_is_newest_first_and_in_pages(
    sara: TestClient, three: list[int]
) -> None:
    first, second, third = three
    assert ids(sara) == [third, second, first]
    assert ids(sara, limit=2) == [third, second]
    assert ids(sara, limit=2, before_id=second) == [first]
    assert sara.get("notifications", params={"limit": 101}).status_code == 422


def test_marking_one_as_read(sara: TestClient, floor: Floor, three: list[int]) -> None:
    first, second, third = three
    reply = sara.post(f"notifications/{second}/read").json()

    assert reply["read_at"] is not None
    assert (reply["site_id"], reply["data"]) == (floor.site, {"balance_egp": 40})
    assert sara.post(f"notifications/{second}/read").json() == reply
    assert ids(sara, unread=True) == [third, first]
    dashboard = sara.get(f"sites/{floor.site}/dashboard").json()
    assert dashboard["unread_notifications"] == 2


def test_marking_all_as_read_only_marks_your_own(
    sara: TestClient, omar: TestClient, three: list[int]
) -> None:
    assert omar.post("notifications/read-all").status_code == 204
    assert ids(sara, unread=True) == three[::-1]

    assert sara.post("notifications/read-all").status_code == 204
    assert ids(sara, unread=True) == []
    assert ids(sara) == three[::-1]


def test_another_person_cannot_read_or_mark_them(
    client: TestClient, omar: TestClient, three: list[int]
) -> None:
    assert ids(omar) == []
    assert omar.post(f"notifications/{three[0]}/read").status_code == 404
    assert client.get("/api/v1/notifications").status_code == 401
