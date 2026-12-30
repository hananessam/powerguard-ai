from fastapi import APIRouter, status

from app.database import SessionDep
from app.models import Meter
from app.routes.dependencies import OwnedMeter, OwnedSite
from app.schemas.meters import MeterChanges, MeterReply, MeterRequest
from app.services import meters

router = APIRouter(prefix="/sites/{site_id}/meter", tags=["meters"])


@router.get("", response_model=MeterReply)
def get_meter(meter: OwnedMeter) -> Meter:
    return meter


@router.post("", status_code=status.HTTP_201_CREATED, response_model=MeterReply)
def connect_meter(body: MeterRequest, site: OwnedSite, session: SessionDep) -> Meter:
    return meters.connect_meter(session, site, body.external_id, body.low_balance_egp)


@router.patch("", response_model=MeterReply)
def change_meter(body: MeterChanges, meter: OwnedMeter, session: SessionDep) -> Meter:
    return meters.change_meter(session, meter, body.sent())


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_meter(meter: OwnedMeter, session: SessionDep) -> None:
    """Its balance history is deleted too."""
    meters.disconnect_meter(session, meter)
