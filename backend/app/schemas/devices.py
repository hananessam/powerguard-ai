from pydantic import BaseModel

from app.models import Device, DeviceType
from app.schemas.types import Changes, Id, Reply, ShortText


class DeviceRequest(BaseModel):
    name: ShortText
    type: DeviceType
    space_id: Id


class DeviceChanges(Changes):
    name: ShortText = None
    type: DeviceType = None
    space_id: Id = None


class DeviceReply(Reply):
    id: int
    name: str
    type: DeviceType
    space_id: int
    is_active: bool


class DeviceWithKeyReply(DeviceReply):
    """Only for a new device or a new key: the key cannot be shown again."""

    device_key: str

    @classmethod
    def build(cls, device: Device, key: str) -> "DeviceWithKeyReply":
        shown = DeviceReply.model_validate(device).model_dump()
        return cls(**shown, device_key=key)
