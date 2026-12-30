from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import build_engine, get_session
from app.main import app


def test_health_says_the_database_is_reachable(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "reachable"}


def test_health_gives_503_when_the_database_is_down(client: TestClient) -> None:
    # Nothing listens on port 1, so the connection is refused at once.
    dead_engine = build_engine(get_settings().database_url.set(host="127.0.0.1", port=1))
    with Session(dead_engine) as dead_session:
        app.dependency_overrides[get_session] = lambda: dead_session
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"detail": "The database is not reachable"}


def test_tests_do_not_use_the_development_database(engine: Engine) -> None:
    with engine.connect() as connection:
        name = connection.scalar(text("SELECT current_database()"))

    assert name == f"{get_settings().postgres_db}_test"
