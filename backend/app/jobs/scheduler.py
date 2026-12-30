"""Scheduled work. It runs inside the backend, so run the backend as one process."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_engine
from app.jobs.balances import read_all_meters
from app.jobs.unusual_use import check_all_sites
from app.services.meter_client import MeterClient


def read_balances(client: MeterClient) -> None:
    with Session(get_engine()) as session:
        read_all_meters(session, client)


def check_unusual_use() -> None:
    with Session(get_engine()) as session:
        check_all_sites(session, datetime.now(UTC))


@contextmanager
def running_scheduler() -> Iterator[None]:
    client = MeterClient(get_settings().meter_api_url)
    scheduler = BackgroundScheduler(
        timezone="UTC",
        # After a pause, run a late job once instead of once for each missed time.
        job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 300},
    )
    scheduler.add_job(read_balances, "cron", minute="*/15", args=[client])
    # Late enough for the sensors to have sent the hour that just ended.
    scheduler.add_job(check_unusual_use, "cron", minute=20)
    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown()
        client.close()
