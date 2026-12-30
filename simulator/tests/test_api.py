from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_now

NOW = datetime(2027, 1, 10, 14, 0, tzinfo=UTC)
SIM = {"external_id": "SIM-001", "balance_egp": 200, "daily_spend_egp": 25}


def set_now(now: datetime) -> None:
    app.dependency_overrides[get_now] = lambda: now


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("SIMULATOR_DB", str(tmp_path / "test.sqlite3"))
    set_now(NOW)
    yield TestClient(app)
    app.dependency_overrides.clear()


def balance(client: TestClient) -> float:
    return client.get("/meters/SIM-001/balance").json()["balance_egp"]


def test_a_new_meter_reports_only_its_balance(client: TestClient) -> None:
    assert client.post("/meters", json=SIM).status_code == 201
    assert client.get("/meters/SIM-001/balance").json() == {
        "external_id": "SIM-001",
        "balance_egp": 200.0,
        "read_at": "2027-01-10T14:00:00Z",
    }


def test_the_balance_falls_and_a_recharge_raises_it(client: TestClient) -> None:
    client.post("/meters", json=SIM)
    set_now(NOW + timedelta(hours=5))
    fallen = balance(client)
    assert fallen < 200
    assert balance(client) == fallen

    reply = client.post("/meters/SIM-001/recharge", json={"amount_egp": 100})
    assert reply.json()["balance_egp"] == pytest.approx(fallen + 100)
    assert balance(client) == reply.json()["balance_egp"]


def test_a_new_daily_spend_changes_only_the_future(client: TestClient) -> None:
    client.post("/meters", json=SIM)
    set_now(NOW + timedelta(hours=5))
    before = balance(client)

    changed = client.patch("/meters/SIM-001", json={"daily_spend_egp": 60})
    assert changed.json()["balance_egp"] == before
    set_now(NOW + timedelta(hours=29))
    assert 54 <= before - balance(client) <= 66


def test_an_unknown_meter_gives_404(client: TestClient) -> None:
    recharge, spend = {"amount_egp": 1}, {"daily_spend_egp": 1}
    assert client.get("/meters/NO/balance").status_code == 404
    assert client.post("/meters/NO/recharge", json=recharge).status_code == 404
    assert client.patch("/meters/NO", json=spend).status_code == 404


def test_a_used_meter_id_is_refused_and_the_first_stays(client: TestClient) -> None:
    client.post("/meters", json=SIM)

    assert client.post("/meters", json=SIM | {"balance_egp": 5}).status_code == 409
    assert balance(client) == 200


@pytest.mark.parametrize("amount", [0, -5, 1.234])
def test_a_bad_amount_is_refused(client: TestClient, amount: float) -> None:
    client.post("/meters", json=SIM)
    reply = client.post("/meters/SIM-001/recharge", json={"amount_egp": amount})

    assert reply.status_code == 422
    assert balance(client) == 200


def test_an_id_that_cannot_be_in_an_address_is_refused(client: TestClient) -> None:
    for external_id in ("a/b", "..", "a b", ""):
        body = SIM | {"external_id": external_id}
        assert client.post("/meters", json=body).status_code == 422
