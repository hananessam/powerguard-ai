from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import build_engine, get_session
from app.main import app


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """A separate test database next to the development one, made if missing."""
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
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()
