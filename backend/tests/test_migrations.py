from alembic import command
from conftest import alembic_config
from sqlalchemy import Engine, inspect

from app.database import Base


def tables(connection) -> set[str]:
    return set(inspect(connection).get_table_names()) - {"alembic_version"}


def test_migrations_build_and_remove_every_table(engine: Engine) -> None:
    # In one transaction that is undone, so the other tests keep their tables.
    with engine.connect() as connection:
        transaction = connection.begin()
        config = alembic_config(connection)

        assert tables(connection) == set(Base.metadata.tables)
        command.downgrade(config, "base")
        assert tables(connection) == set()
        command.upgrade(config, "head")
        assert tables(connection) == set(Base.metadata.tables)

        transaction.rollback()


def test_migrations_match_the_models(engine: Engine) -> None:
    with engine.connect() as connection:
        command.check(alembic_config(connection))
