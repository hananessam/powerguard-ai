from collections.abc import Sequence

from fastapi import APIRouter, status

from app.database import SessionDep
from app.models import Device
from app.routes.dependencies import OwnedDevice, OwnedSite
from app.schemas.devices import (
    DeviceChanges,
    DeviceReply,
    DeviceRequest,
    DeviceWithKeyReply,
)
from app.services import devices

router = APIRouter(tags=["devices"])


@router.get("/sites/{site_id}/devices", response_model=list[DeviceReply])
def list_devices(site: OwnedSite, session: SessionDep) -> Sequence[Device]:
    return devices.list_devices(session, site)


@router.post("/sites/{site_id}/devices", status_code=status.HTTP_201_CREATED)
def add_device(
    body: DeviceRequest, site: OwnedSite, session: SessionDep
) -> DeviceWithKeyReply:
    device, key = devices.add_device(session, site, body.name, body.type, body.space_id)
    return DeviceWithKeyReply.build(device, key)


@router.patch("/devices/{device_id}", response_model=DeviceReply)
def change_device(
    body: DeviceChanges, device: OwnedDevice, session: SessionDep
) -> Device:
    return devices.change_device(session, device, body.sent())


@router.delete("/devices/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(device: OwnedDevice, session: SessionDep) -> None:
    """Switches the device off. Its past readings still count."""
    devices.switch_off(session, device)


@router.post("/devices/{device_id}/new-key")
def new_key(device: OwnedDevice, session: SessionDep) -> DeviceWithKeyReply:
    """The old key stops working at once."""
    key = devices.replace_key(session, device)
    return DeviceWithKeyReply.build(device, key)
