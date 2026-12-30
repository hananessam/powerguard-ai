from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clock import get_now
from app.main import app
from app.models import User

SARA = {"name": "Sara", "email": "sara@example.com", "password": "at-least-8"}
NOW = datetime(2027, 1, 10, 14, 0, tzinfo=UTC)


def set_now(now: datetime) -> None:
    app.dependency_overrides[get_now] = lambda: now


def register(client: TestClient, **changes: str):
    return client.post("/api/v1/auth/register", json=SARA | changes)


def login(client: TestClient, **changes: str):
    body = {"email": SARA["email"], "password": SARA["password"]} | changes
    return client.post("/api/v1/auth/login", json=body)


def me(client: TestClient, token: str):
    return client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})


def test_register_then_login_then_me(client: TestClient) -> None:
    registered = register(client)
    assert registered.status_code == 201
    assert registered.json() == {
        "id": registered.json()["id"],
        "name": "Sara",
        "email": "sara@example.com",
    }

    logged_in = login(client)
    assert logged_in.status_code == 200
    assert logged_in.json()["token_type"] == "bearer"

    response = me(client, logged_in.json()["access_token"])
    assert response.status_code == 200
    assert response.json() == registered.json()


def test_the_password_is_stored_as_an_argon2_hash(
    client: TestClient, session: Session
) -> None:
    register(client)

    stored = session.scalars(select(User.password_hash)).one()
    assert stored.startswith("$argon2id$")
    assert SARA["password"] not in stored


def test_email_ignores_upper_and_lower_case(client: TestClient) -> None:
    assert register(client, email="Sara@Example.com").json()["email"] == SARA["email"]
    assert register(client).status_code == 409
    assert login(client, email="SARA@example.com").status_code == 200


def test_a_used_email_is_refused_and_the_first_account_stays(client: TestClient) -> None:
    register(client)

    assert register(client, name="Other", password="another-one").status_code == 409
    assert login(client).status_code == 200


@pytest.mark.parametrize(
    "changes",
    [
        {"password": "7-chars"},
        {"email": "not-an-email"},
        {"name": "  "},
        {"name": "a\x00b"},
    ],
)
def test_register_refuses_bad_details_without_repeating_the_password(
    client: TestClient, changes: dict[str, str]
) -> None:
    response = register(client, **changes)

    assert response.status_code == 422
    assert (SARA | changes)["password"] not in response.text


def test_a_missing_field_does_not_repeat_the_password(client: TestClient) -> None:
    body = {key: value for key, value in SARA.items() if key != "name"}
    response = client.post("/api/v1/auth/register", json=body)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "name"]
    assert SARA["password"] not in response.text


def test_a_wrong_email_and_a_wrong_password_look_the_same(client: TestClient) -> None:
    register(client)
    wrong_email = login(client, email="nobody@example.com")
    wrong_password = login(client, password="wrong-password")

    assert wrong_email.status_code == wrong_password.status_code == 401
    assert wrong_email.json() == wrong_password.json()


def test_me_needs_a_real_token(client: TestClient) -> None:
    user_id = register(client).json()["id"]
    forged = jwt.encode(
        {"sub": str(user_id), "exp": datetime.now(UTC) + timedelta(hours=1)},
        "x" * 32,
        algorithm="HS256",
    )

    assert client.get("/api/v1/me").status_code == 401
    assert me(client, "nonsense").status_code == 401
    assert me(client, forged).status_code == 401


def test_a_token_lasts_24_hours(client: TestClient) -> None:
    register(client)
    set_now(NOW)
    token = login(client).json()["access_token"]

    set_now(NOW + timedelta(hours=24) - timedelta(seconds=1))
    assert me(client, token).status_code == 200
    set_now(NOW + timedelta(hours=24))
    assert me(client, token).status_code == 401


def test_the_token_of_a_deleted_account_is_refused(
    client: TestClient, session: Session
) -> None:
    register(client)
    token = login(client).json()["access_token"]
    session.delete(session.scalars(select(User)).one())
    session.commit()

    assert me(client, token).status_code == 401
