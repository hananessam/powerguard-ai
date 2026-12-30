from datetime import datetime

from app.ai import ForecastStatus
from app.schemas.types import Egp, Kwh, Reply


class SpendingForecastReply(Reply):
    status: ForecastStatus
    next_day: Egp | None
    next_7_days: Egp | None
    next_30_days: Egp | None


class UseForecastReply(Reply):
    status: ForecastStatus
    next_day: Kwh | None
    next_7_days: Kwh | None
    next_30_days: Kwh | None


class ForecastReply(Reply):
    days_left: float | None
    spending_egp: SpendingForecastReply
    use_kwh: UseForecastReply


class AnomalyReply(Reply):
    device_id: int | None
    hour_start: datetime
    kwh: Kwh
    usual_kwh: Kwh


class AnomaliesReply(Reply):
    items: list[AnomalyReply]


class RecommendationReply(Reply):
    code: str
    data: dict[str, int | float]


class RecommendationsReply(Reply):
    items: list[RecommendationReply]
