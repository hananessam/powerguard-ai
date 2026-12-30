"""Keeps the meters in a small SQLite file."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from datetime import datetime
from decimal import Decimal

from app.meter import Meter

# Money is kept as text, because SQLite has no exact decimal type.
SCHEMA = """
CREATE TABLE IF NOT EXISTS meters (
    external_id TEXT PRIMARY KEY,
    balance_egp TEXT NOT NULL,
    daily_spend_egp TEXT NOT NULL,
    saved_at TEXT NOT NULL
)
"""


class MeterExists(Exception):
    pass


class MeterNotFound(Exception):
    pass


class MeterStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def add(self, meter: Meter) -> None:
        try:
            self._connection.execute(
                "INSERT INTO meters VALUES (?, ?, ?, ?)",
                (
                    meter.external_id,
                    str(meter.balance_egp),
                    str(meter.daily_spend_egp),
                    meter.saved_at.isoformat(),
                ),
            )
        except sqlite3.IntegrityError as error:
            raise MeterExists from error

    def get(self, external_id: str) -> Meter:
        row = self._connection.execute(
            "SELECT external_id, balance_egp, daily_spend_egp, saved_at"
            " FROM meters WHERE external_id = ?",
            (external_id,),
        ).fetchone()
        if row is None:
            raise MeterNotFound
        return Meter(
            external_id=row[0],
            balance_egp=Decimal(row[1]),
            daily_spend_egp=Decimal(row[2]),
            saved_at=datetime.fromisoformat(row[3]),
        )

    def save(self, meter: Meter) -> None:
        self._connection.execute(
            "UPDATE meters SET balance_egp = ?, daily_spend_egp = ?, saved_at = ?"
            " WHERE external_id = ?",
            (
                str(meter.balance_egp),
                str(meter.daily_spend_egp),
                meter.saved_at.isoformat(),
                meter.external_id,
            ),
        )


def open_store() -> Iterator[MeterStore]:
    """One transaction for each request, so two recharges at once both count."""
    path = os.environ.get("SIMULATOR_DB", "simulator.sqlite3")
    # FastAPI may open and use it in different threads, but never at once.
    connection = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
    with closing(connection):
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(SCHEMA)
        try:
            yield MeterStore(connection)
        except BaseException:
            connection.execute("ROLLBACK")
            raise
        connection.execute("COMMIT")
