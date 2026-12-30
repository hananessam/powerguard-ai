from fastapi import APIRouter

from app.clock import NowDep
from app.database import SessionDep
from app.routes.dependencies import SendingDevice
from app.schemas.readings import ReadingsReply, ReadingsRequest
from app.services.energy import save_readings

router = APIRouter(tags=["sensors"])


@router.post("/readings")
def add_readings(
    body: ReadingsRequest, device: SendingDevice, session: SessionDep, now: NowDep
) -> ReadingsReply:
    """For sensors. Sending the same period again is safe."""
    readings = [(reading.period_start, reading.kwh) for reading in body.readings]
    accepted = save_readings(session, device, readings, now)
    return ReadingsReply(accepted=accepted, duplicates=len(readings) - accepted)
