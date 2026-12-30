"""Scheduled work. It runs inside the backend, so run the backend as one process."""

from collections.abc import Iterator
from contextlib import contextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_engine
from app.services.balances import read_all_meters
from app.services.meter_client import MeterClient


def read_balances(client: MeterClient) -> None:
    with Session(get_engine()) as session:
        read_all_meters(session, client)


@contextmanager
def running_scheduler() -> Iterator[None]:
    client = MeterClient(get_settings().meter_api_url)
    scheduler = BackgroundScheduler(
        timezone="UTC",
        # After a pause, run a late job once instead of once for each missed time.
        job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 300},
    )
    scheduler.add_job(read_balances, "cron", minute="*/15", args=[client])
    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown()
        client.close()
