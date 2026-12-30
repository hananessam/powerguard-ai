from datetime import datetime

from app.schemas.types import Egp, Kwh, Percent, Reply


class LastBalanceReply(Reply):
    egp: Egp
    read_at: datetime
    is_stale: bool


class SpendingReply(Reply):
    today: Egp | None
    week: Egp | None
    month: Egp | None


class UseReply(Reply):
    today: Kwh | None
    week: Kwh | None
    month: Kwh | None


class DashboardReply(Reply):
    balance: LastBalanceReply | None
    days_left: float | None
    spending_egp: SpendingReply | None
    use_kwh: UseReply | None
    unread_notifications: int


class UsagePointReply(Reply):
    start: datetime
    kwh: Kwh | None
    spending_egp: Egp | None


class UsageReply(Reply):
    points: list[UsagePointReply]


class ShareReply(Reply):
    id: int
    name: str
    parent_id: int | None
    kwh: Kwh | None
    percent: Percent | None


class BreakdownReply(Reply):
    items: list[ShareReply]


class RoomCostReply(Reply):
    space_id: int
    name: str
    kwh: Kwh | None
    egp: Egp | None


class RoomCostsReply(Reply):
    month: str
    is_final: bool
    total_kwh: Kwh | None
    total_egp: Egp | None
    rooms: list[RoomCostReply]
