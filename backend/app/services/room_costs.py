from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_DOWN, Decimal

from sqlalchemy.orm import Session

from app.models import Site, SpaceKind
from app.services import cairo_time
from app.services.devices import list_devices
from app.services.spaces import list_spaces
from app.services.tariff import Tariff
from app.services.usage import kwh_by_device


@dataclass(frozen=True)
class RoomCost:
    """`None` for a room that sent no readings: its use is not known."""

    space_id: int
    name: str
    kwh: Decimal | None
    egp: Decimal | None


@dataclass(frozen=True)
class RoomCosts:
    month: str
    is_final: bool
    total_kwh: Decimal | None
    total_egp: Decimal | None
    rooms: list[RoomCost]


def room_costs(
    session: Session, site: Site, first_day: date, tariff: Tariff, now: datetime
) -> RoomCosts:
    start = cairo_time.start_of(first_day)
    end = cairo_time.start_of(cairo_time.first_day_of_next_month(first_day))
    rooms = [s for s in list_spaces(session, site) if s.kind == SpaceKind.ROOM]
    room_ids = {room.id for room in rooms}

    by_device = kwh_by_device(session, site, start, end)
    used: dict[int, Decimal] = {}
    for device in list_devices(session, site):
        if device.id in by_device and device.space_id in room_ids:
            before = used.get(device.space_id, Decimal(0))
            used[device.space_id] = before + by_device[device.id]

    total_kwh = sum(used.values()) if used else None
    total_egp = tariff.cost(total_kwh) if used else None
    shares = share_cost(total_egp, used) if used else {}
    return RoomCosts(
        month=f"{first_day:%Y-%m}",
        is_final=now >= end,
        total_kwh=total_kwh,
        total_egp=total_egp,
        rooms=[
            RoomCost(room.id, room.name, used.get(room.id), shares.get(room.id))
            for room in rooms
        ],
    )


def share_cost(total_egp: Decimal, used: dict[int, Decimal]) -> dict[int, Decimal]:
    """Each room pays for its part of the use, and the parts add up exactly.

    Every part is rounded down, so what is left over is never negative. It goes to
    the room with the highest use."""
    total_kwh = sum(used.values())
    if total_kwh == 0:
        return dict.fromkeys(used, Decimal(0))
    shares = {
        room_id: (total_egp * kwh / total_kwh).quantize(
            Decimal("0.01"), rounding=ROUND_DOWN
        )
        for room_id, kwh in used.items()
    }
    highest = max(used, key=lambda room_id: used[room_id])
    shares[highest] += total_egp - sum(shares.values())
    return shares
