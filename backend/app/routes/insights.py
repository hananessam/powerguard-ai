from datetime import timedelta

from fastapi import APIRouter

from app.clock import NowDep
from app.database import SessionDep
from app.routes.dependencies import OwnedSite
from app.schemas.insights import AnomaliesReply, ForecastReply, RecommendationsReply
from app.services import insights

router = APIRouter(prefix="/sites/{site_id}", tags=["insights"])

DAY = timedelta(hours=24)


@router.get("/forecast")
def forecast(site: OwnedSite, session: SessionDep, now: NowDep) -> ForecastReply:
    return ForecastReply.model_validate(insights.site_forecast(session, site, now))


@router.get("/anomalies")
def anomalies(site: OwnedSite, session: SessionDep, now: NowDep) -> AnomaliesReply:
    """The last 24 hours. `device_id` is null for the whole site."""
    items = insights.site_anomalies(session, site, now, since=now - DAY)
    return AnomaliesReply.model_validate({"items": items})


@router.get("/recommendations")
def recommendations(
    site: OwnedSite, session: SessionDep, now: NowDep
) -> RecommendationsReply:
    items = insights.site_recommendations(session, site, now)
    return RecommendationsReply.model_validate({"items": items})
