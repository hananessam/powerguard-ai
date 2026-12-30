from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
import seed_demo
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import BalanceReading, EnergyReading
from app.services.balances import balance_changes
from app.services.errors import Conflict

NOW = datetime(2027, 1, 10, 14, 0, tzinfo=UTC)
# 30 whole days, then today from midnight in Cairo (22:00 UTC) to now.
PERIODS = 30 * 96 + 16 * 4


@pytest.fixture
def meters() -> list[tuple[str, Decimal, Decimal]]:
    return []


@pytest.fixture
def demo(session: Session, meters: list) -> seed_demo.Demo:
    return seed_demo.seed(session, NOW, lambda *meter: meters.append(meter))


def test_30_days_of_readings_up_to_now(session: Session, demo: seed_demo.Demo) -> None:
    query = select(
        func.count(),
        func.min(EnergyReading.period_start),
        func.max(EnergyReading.period_start),
    )
    assert session.execute(query).one() == (
        4 * PERIODS,
        datetime(2026, 12, 10, 22, 0, tzinfo=UTC),
        NOW - timedelta(minutes=15),
    )
    assert session.scalar(select(func.count(BalanceReading.id))) == PERIODS


def test_the_balance_falls_has_recharges_and_ends_where_the_simulator_starts(
    session: Session, demo: seed_demo.Demo, meters: list
) -> None:
    query = select(BalanceReading.read_at, BalanceReading.balance_egp)
    readings = session.execute(query.order_by(BalanceReading.read_at)).all()
    changes = list(balance_changes([tuple(row) for row in readings]))
    spent = sum(change.spent_egp for change in changes)

    assert min(balance for _, balance in readings) > 0
    assert sum(change.recharged_egp > 0 for change in changes) >= 3
    assert readings[-1] == (NOW, seed_demo.LAST_BALANCE_EGP)

    [(meter_id, balance, daily_spend)] = meters
    assert (meter_id, balance) == (demo.meter_id, seed_demo.LAST_BALANCE_EGP)
    assert float(daily_spend) == pytest.approx(float(spent) * 96 / PERIODS, rel=0.02)


def test_it_refuses_to_run_twice(session: Session, demo: seed_demo.Demo) -> None:
    with pytest.raises(Conflict):
        seed_demo.seed(session, NOW, lambda *meter: None)


def test_the_demo_account_can_log_in(client: TestClient, demo: seed_demo.Demo) -> None:
    body = {"email": seed_demo.EMAIL, "password": seed_demo.PASSWORD}
    assert client.post("/api/v1/auth/login", json=body).status_code == 200
