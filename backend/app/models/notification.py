from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Record, one_of


class NotificationType(StrEnum):
    LOW_BALANCE = "low_balance"
    RUNNING_OUT_SOON = "running_out_soon"
    UNUSUAL_USE = "unusual_use"


class Notification(Record):
    """The app writes the text, in Arabic or English, from the type and the data.

    `device_id` is empty when it is about the whole site."""

    __tablename__ = "notifications"

    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="CASCADE"), index=True
    )
    device_id: Mapped[int | None] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"), index=True
    )
    type: Mapped[NotificationType] = mapped_column(one_of(NotificationType, "type"))
    data: Mapped[dict[str, float | str]] = mapped_column(JSONB)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
