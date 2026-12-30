from logging.config import fileConfig

from alembic import context

from app.database import Base, get_engine

fileConfig(context.config.config_file_name, disable_existing_loggers=False)


def run_migrations() -> None:
    with get_engine().connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported: run against a database.")
run_migrations()
