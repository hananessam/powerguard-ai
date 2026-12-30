from enum import StrEnum

from sqlalchemy import ForeignKey, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Record, one_of


class DeviceType(StrEnum):
    AC = "ac"
    FRIDGE = "fridge"
    WASHER = "washer"
    LIGHTING = "lighting"
    ROOM_CIRCUIT = "room_circuit"
    OTHER = "other"


class Device(Record):
    __tablename__ = "devices"

    space_id: Mapped[int] = mapped_column(
        ForeignKey("spaces.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    type: Mapped[DeviceType] = mapped_column(one_of(DeviceType, "type"))
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
