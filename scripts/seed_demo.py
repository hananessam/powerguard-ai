"""Makes a demo account: a floor with two rooms and 30 days of readings.

    docker compose exec backend python /scripts/seed_demo.py

It refuses to run when the demo account already exists. All of it is saved, or
nothing is.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
from fake_sensors import PERIOD, periods_between, quarter_hour
from load_profiles import CAIRO, kwh_for
from sqlalchemy import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_engine
from app.models import (
    BalanceReading,
    Device,
    DeviceType,
    EnergyReading,
    SiteType,
    SpaceKind,
)
from app.services import accounts, devices, meters, sites, spaces
from app.services.alerts import alert_about_unusual_use
from app.services.errors import Conflict

EMAIL = "demo@example.com"
PASSWORD = "demo-password"
DAYS = 30

# Made up, only to turn the demo's kWh into a believable fall of the balance.
EGP_PER_KWH = Decimal("1.5")
RECHARGE_EGP = Decimal(300)
HIGHEST_BALANCE_EGP = Decimal(340)
LAST_BALANCE_EGP = Decimal(120)

# In the last full hour, so that the demo has something unusual to find.
RISING_DEVICE = "Room 1 AC"
RISE = 3

# Adds a meter to the simulator: its id, balance and daily spending.
AddMeter = Callable[[str, Decimal, Decimal], None]


@dataclass(frozen=True)
class Demo:
    meter_id: str
    device_keys: list[tuple[DeviceType, str]]


def seed(session: Session, now: datetime, add_meter: AddMeter) -> Demo:
    user = accounts.register(session, "Demo", EMAIL, PASSWORD)
    site = sites.add_site(session, user, "Demo housing", SiteType.STUDENT_HOUSING)
    floor = spaces.add_space(session, site, "Floor 1", SpaceKind.FLOOR, None)
    room_1, room_2 = (
        spaces.add_space(session, site, name, SpaceKind.ROOM, floor.id)
        for name in ("Room 1", "Room 2")
    )
    added = [
        devices.add_device(session, site, name, type, space.id)
        for name, type, space in (
            ("Room 1 AC", DeviceType.AC, room_1),
            ("Room 1 lights", DeviceType.LIGHTING, room_1),
            ("Room 2 circuit", DeviceType.ROOM_CIRCUIT, room_2),
            ("Corridor lights", DeviceType.LIGHTING, floor),
        )
    ]

    periods = periods_between(first_midnight(now), now)
    last_hour = now.replace(minute=0) - timedelta(hours=1)
    used = []
    for device, key in added:
        # The key is also what fake_sensors.py uses, so it carries on the pattern.
        kwh = [Decimal(str(kwh_for(device.type, key, period))) for period in periods]
        if device.name == RISING_DEVICE:
            kwh = [
                value * RISE if period.replace(minute=0) == last_hour else value
                for period, value in zip(periods, kwh, strict=True)
            ]
        add_energy(session, device, periods, kwh)
        used.append(kwh)
    spent = [
        (sum(kwh, Decimal(0)) * EGP_PER_KWH).quantize(Decimal("0.01"))
        for kwh in zip(*used, strict=True)
    ]

    # A new id each time, because the simulator keeps the meters of older demos.
    meter_id = f"DEMO-{now:%Y%m%d-%H%M%S}"
    meter = meters.connect_meter(session, site, meter_id, Decimal(50))
    session.execute(
        insert(BalanceReading),
        [
            {"meter_id": meter.id, "read_at": period + PERIOD, "balance_egp": balance}
            for period, balance in zip(periods, balances_after(spent), strict=True)
        ],
    )
    alert_about_unusual_use(session, site, now)

    daily_spend = (sum(spent) * 96 / len(spent)).quantize(Decimal("0.01"))
    add_meter(meter_id, LAST_BALANCE_EGP, daily_spend)
    return Demo(meter_id, [(device.type, key) for device, key in added])


def first_midnight(now: datetime) -> datetime:
    """Midnight in Cairo, so that the demo has whole days and then today."""
    day = now.astimezone(CAIRO).date() - timedelta(days=DAYS)
    return datetime(day.year, day.month, day.day, tzinfo=CAIRO).astimezone(UTC)


def add_energy(
    session: Session, device: Device, periods: list[datetime], used: list[Decimal]
) -> None:
    session.execute(
        insert(EnergyReading),
        [
            {"device_id": device.id, "period_start": period, "kwh": kwh}
            for period, kwh in zip(periods, used, strict=True)
        ],
    )


def balances_after(spent: list[Decimal]) -> list[Decimal]:
    """The balance after each period. It is worked out from the end back to the
    start, so that every demo ends with the same balance."""
    balances = []
    balance = LAST_BALANCE_EGP
    for amount in reversed(spent):
        balances.append(balance)
        balance += amount
        if balance > HIGHEST_BALANCE_EGP:
            balance -= RECHARGE_EGP
    return balances[::-1]


def add_to_simulator(meter_id: str, balance: Decimal, daily_spend: Decimal) -> None:
    body = {
        "external_id": meter_id,
        "balance_egp": float(balance),
        "daily_spend_egp": float(daily_spend),
    }
    url = f"{get_settings().meter_api_url}/meters"
    httpx.post(url, json=body, timeout=5).raise_for_status()


def main() -> None:
    now = quarter_hour(datetime.now(UTC))
    # The services save as they go; the outer transaction makes it all or nothing.
    with get_engine().begin() as connection:
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            try:
                demo = seed(session, now, add_to_simulator)
            except Conflict as error:
                raise SystemExit(f"Nothing was changed: {error.message}") from None
            except httpx.HTTPError as error:
                raise SystemExit(
                    f"Nothing was changed: the meter simulator failed ({error})"
                ) from None
            session.commit()

    sensors = " ".join(f"--device {type}={key}" for type, key in demo.device_keys)
    print(f"Login: {EMAIL} / {PASSWORD}")
    print(f"Meter in the simulator: {demo.meter_id}")
    print("To keep the sensors sending, run this on your machine:")
    print(f"python3 scripts/fake_sensors.py {sensors}")


if __name__ == "__main__":
    main()
