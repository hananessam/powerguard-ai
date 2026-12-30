from datetime import date
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.clock import NowDep
from app.database import SessionDep
from app.routes.dependencies import OwnedSite
from app.schemas.reports import (
    BreakdownReply,
    DashboardReply,
    RoomCostsReply,
    UsageReply,
)
from app.services import usage
from app.services.dashboard import build_dashboard
from app.services.room_costs import room_costs
from app.services.tariff import Tariff, get_tariff

router = APIRouter(prefix="/sites/{site_id}", tags=["reports"])

# Far enough for any reading, and never outside what a date can hold.
Day = Annotated[date, Query(ge=date(2000, 1, 1), le=date(2099, 12, 31))]


class BreakdownBy(StrEnum):
    SPACE = "space"
    DEVICE = "device"


def get_dates(
    first: Annotated[Day, Query(alias="from")], last: Annotated[Day, Query(alias="to")]
) -> usage.DateRange:
    return usage.DateRange(first, last)


DatesDep = Annotated[usage.DateRange, Depends(get_dates)]


@router.get("/dashboard")
def dashboard(site: OwnedSite, session: SessionDep, now: NowDep) -> DashboardReply:
    return DashboardReply.model_validate(build_dashboard(session, site, now))


@router.get("/usage")
def usage_points(
    site: OwnedSite, session: SessionDep, dates: DatesDep, group_by: usage.GroupBy
) -> UsageReply:
    points = usage.usage_points(session, site, dates, group_by)
    return UsageReply.model_validate({"points": points})


@router.get("/usage/breakdown")
def breakdown(
    site: OwnedSite, session: SessionDep, dates: DatesDep, by: BreakdownBy
) -> BreakdownReply:
    """For devices, `parent_id` is the space that the device is in."""
    share = usage.share_by_space if by == BreakdownBy.SPACE else usage.share_by_device
    return BreakdownReply.model_validate({"items": share(session, site, dates)})


@router.get("/room-costs")
def costs(
    site: OwnedSite,
    session: SessionDep,
    now: NowDep,
    tariff: Annotated[Tariff, Depends(get_tariff)],
    month: Annotated[str, Query(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")],
) -> RoomCostsReply:
    """An estimate from the tariff, not the money taken from the meter."""
    first_day = date.fromisoformat(f"{month}-01")
    return RoomCostsReply.model_validate(
        room_costs(session, site, first_day, tariff, now)
    )
