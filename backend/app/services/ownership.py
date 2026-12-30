"""Finds things by id, only inside the sites of one person."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Device, Meter, Notification, Site, Space, User
from app.services.errors import NotFound


def find_site(session: Session, user: User, site_id: int) -> Site:
    query = select(Site).where(Site.id == site_id, Site.owner_id == user.id)
    return _found(session.scalar(query), "Site")


def find_space(session: Session, user: User, space_id: int) -> Space:
    query = (
        select(Space)
        .join(Site, Site.id == Space.site_id)
        .where(Space.id == space_id, Site.owner_id == user.id)
    )
    return _found(session.scalar(query), "Space")


def find_device(session: Session, user: User, device_id: int) -> Device:
    query = (
        select(Device)
        .join(Space, Space.id == Device.space_id)
        .join(Site, Site.id == Space.site_id)
        .where(Device.id == device_id, Site.owner_id == user.id)
    )
    return _found(session.scalar(query), "Device")


def find_meter(session: Session, user: User, site_id: int) -> Meter:
    site = find_site(session, user, site_id)
    query = select(Meter).where(Meter.site_id == site.id)
    return _found(session.scalar(query), "Meter")


def find_notification(
    session: Session, user: User, notification_id: int
) -> Notification:
    query = (
        select(Notification)
        .join(Site, Site.id == Notification.site_id)
        .where(Notification.id == notification_id, Site.owner_id == user.id)
    )
    return _found(session.scalar(query), "Notification")


def _found[T](item: T | None, what: str) -> T:
    if item is None:
        raise NotFound(f"{what} not found")
    return item
