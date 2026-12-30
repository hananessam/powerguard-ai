from typing import Annotated

from fastapi import APIRouter, Query, status

from app.clock import NowDep
from app.database import SessionDep
from app.models import Notification
from app.routes.dependencies import CurrentUser, OwnedNotification
from app.schemas.notifications import NotificationReply, NotificationsReply
from app.schemas.types import Id
from app.services import notifications

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_notifications(
    user: CurrentUser,
    session: SessionDep,
    unread: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    before_id: Id | None = None,
) -> NotificationsReply:
    """Newest first. For the next page, send the last id as `before_id`."""
    items = notifications.list_notifications(session, user, unread, limit, before_id)
    return NotificationsReply.model_validate({"items": items})


@router.post("/read-all", status_code=status.HTTP_204_NO_CONTENT)
def mark_all_read(user: CurrentUser, session: SessionDep, now: NowDep) -> None:
    notifications.mark_all_read(session, user, now)


@router.post("/{notification_id}/read", response_model=NotificationReply)
def mark_read(
    notification: OwnedNotification, session: SessionDep, now: NowDep
) -> Notification:
    return notifications.mark_read(session, notification, now)
