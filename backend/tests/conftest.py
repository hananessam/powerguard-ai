from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from places import Floor, add_floor
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import build_engine, get_session
from app.main import app

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def alembic_config(connection: Connection) -> Config:
    config = Config(ALEMBIC_INI)
    config.attributes["connection"] = connection
    return config


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """A separate test database, made if missing and rebuilt by the migrations."""
    dev_url = get_settings().database_url
    test_name = f"{dev_url.database}_test"

    admin = create_engine(dev_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        exists = connection.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": test_name}
        )
        if not exists:
            quoted = admin.dialect.identifier_preparer.quote(test_name)
            connection.execute(text(f"CREATE DATABASE {quoted}"))
    admin.dispose()

    engine = build_engine(dev_url.set(database=test_name))
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
        command.upgrade(alembic_config(connection), "head")
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """Everything a test saves is undone at its end, even what the code commits."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def sign_up(client: TestClient, name: str) -> TestClient:
    """A client that is signed in as a new person."""
    account = {"email": f"{name.lower()}@example.com", "password": "at-least-8"}
    client.post("/api/v1/auth/register", json=account | {"name": name})
    token = client.post("/api/v1/auth/login", json=account).json()["access_token"]
    return TestClient(
        app,
        base_url="http://testserver/api/v1/",
        headers={"Authorization": f"Bearer {token}"},
    )


@pytest.fixture
def sara(client: TestClient) -> TestClient:
    return sign_up(client, "Sara")


@pytest.fixture
def omar(client: TestClient) -> TestClient:
    return sign_up(client, "Omar")


@pytest.fixture
def floor(sara: TestClient) -> Floor:
    return add_floor(sara)
