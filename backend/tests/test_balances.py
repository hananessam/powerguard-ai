from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from places import Floor, add_site, created
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.jobs.balances import read_all_meters
from app.models import BalanceReading
from app.services.balances import balance_changes
from app.services.meter_client import MeterClient

NOON = datetime(2027, 1, 10, 12, 0, tzinfo=UTC)


def test_a_fall_is_spending_and_a_rise_is_a_recharge() -> None:
    times = [NOON + timedelta(minutes=15 * n) for n in range(4)]
    balances = [Decimal(text) for text in ("50.00", "48.50", "148.00", "148.00")]

    changes = list(balance_changes(zip(times, balances, strict=True)))

    assert [(c.at, c.spent_egp, c.recharged_egp) for c in changes] == [
        (times[1], Decimal("1.50"), 0),
        (times[2], 0, Decimal("99.50")),
        (times[3], 0, 0),
    ]


def test_one_reading_alone_says_nothing_about_spending() -> None:
    assert list(balance_changes([(NOON, Decimal(50))])) == []


def answer(external_id: str, **changes: object) -> httpx.Response:
    body = {
        "external_id": external_id,
        "balance_egp": 148.25,
        "read_at": "2027-01-10T12:00:00Z",
    }
    return httpx.Response(200, json=body | changes)


def client_with(handler) -> MeterClient:
    return MeterClient("http://meter", transport=httpx.MockTransport(handler))


def saved(session: Session) -> list[tuple[Decimal, datetime]]:
    query = select(BalanceReading.balance_egp, BalanceReading.read_at)
    return [tuple(row) for row in session.execute(query)]


def test_the_balance_is_saved_once_for_each_time(
    session: Session, floor: Floor
) -> None:
    client = client_with(lambda request: answer("SIM-001"))

    read_all_meters(session, client)
    read_all_meters(session, client)

    assert saved(session) == [(Decimal("148.25"), NOON)]


def no_answer(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout("too slow", request=request)


@pytest.mark.parametrize(
    "handler",
    [
        no_answer,
        lambda request: httpx.Response(500),
        lambda request: httpx.Response(200, text="not json"),
        lambda request: answer("SIM-001", balance_egp=None),
        lambda request: answer("SIM-001", balance_egp=-1),
        lambda request: answer("SIM-999"),
    ],
)
def test_nothing_is_saved_without_a_real_balance(
    session: Session, floor: Floor, handler
) -> None:
    read_all_meters(session, client_with(handler))

    assert saved(session) == []


def test_one_failing_meter_does_not_stop_the_others(
    sara: TestClient, session: Session, floor: Floor
) -> None:
    second = add_site(sara, "Home")
    created(sara.post(f"sites/{second}/meter", json={"external_id": "SIM-002"}))

    def handler(request: httpx.Request) -> httpx.Response:
        if "SIM-001" in request.url.path:
            return no_answer(request)
        return answer("SIM-002")

    read_all_meters(session, client_with(handler))

    assert len(saved(session)) == 1
