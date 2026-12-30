from datetime import datetime

from app.models import NotificationType
from app.schemas.types import Reply


class NotificationReply(Reply):
    id: int
    site_id: int
    device_id: int | None
    type: NotificationType
    data: dict[str, float | str]
    created_at: datetime
    read_at: datetime | None


class NotificationsReply(Reply):
    items: list[NotificationReply]
