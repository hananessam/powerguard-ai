from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Notification, Site, User


def list_notifications(
    session: Session, user: User, unread: bool, limit: int, before_id: int | None
) -> Sequence[Notification]:
    """Newest first. For the next page, pass the last id as `before_id`."""
    query = (
        select(Notification)
        .where(Notification.site_id.in_(_sites_of(user)))
        .order_by(Notification.id.desc())
        .limit(limit)
    )
    if unread:
        query = query.where(Notification.read_at.is_(None))
    if before_id is not None:
        query = query.where(Notification.id < before_id)
    return session.scalars(query).all()


def mark_read(
    session: Session, notification: Notification, now: datetime
) -> Notification:
    if notification.read_at is None:
        notification.read_at = now
        session.commit()
    return notification


def mark_all_read(session: Session, user: User, now: datetime) -> None:
    session.execute(
        update(Notification)
        .where(
            Notification.site_id.in_(_sites_of(user)), Notification.read_at.is_(None)
        )
        .values(read_at=now)
    )
    session.commit()


def count_unread(session: Session, site: Site) -> int:
    query = select(func.count(Notification.id)).where(
        Notification.site_id == site.id, Notification.read_at.is_(None)
    )
    return session.scalar(query)


def _sites_of(user: User):
    return select(Site.id).where(Site.owner_id == user.id)
