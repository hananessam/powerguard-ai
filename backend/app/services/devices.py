import hashlib
import secrets
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Device, DeviceType, Site, Space
from app.services.errors import Conflict
from app.services.spaces import find_in_site


def hash_key(key: str) -> str:
    """Plain SHA-256 is enough: the key is long and random, unlike a password."""
    return hashlib.sha256(key.encode()).hexdigest()


def list_devices(session: Session, site: Site) -> Sequence[Device]:
    query = (
        select(Device)
        .join(Space, Space.id == Device.space_id)
        .where(Space.site_id == site.id)
        .order_by(Device.id)
    )
    return session.scalars(query).all()


def find_by_key(session: Session, key: str) -> Device | None:
    """None too when the device is switched off."""
    query = select(Device).where(Device.key_hash == hash_key(key), Device.is_active)
    return session.scalar(query)


def add_device(
    session: Session, site: Site, name: str, type: DeviceType, space_id: int
) -> tuple[Device, str]:
    """The device and its key. Only the hash of the key is kept."""
    space = find_in_site(session, site.id, space_id)
    key = _new_key()
    device = Device(space_id=space.id, name=name, type=type, key_hash=hash_key(key))
    session.add(device)
    session.commit()
    return device, key


def change_device(
    session: Session, device: Device, changes: dict[str, object]
) -> Device:
    if "space_id" in changes:
        # Not to another site: the device's past readings would move with it.
        current = session.get_one(Space, device.space_id)
        find_in_site(session, current.site_id, changes["space_id"])
    for field, value in changes.items():
        setattr(device, field, value)
    session.commit()
    return device


def switch_off(session: Session, device: Device) -> None:
    device.is_active = False
    session.commit()


def replace_key(session: Session, device: Device) -> str:
    if not device.is_active:
        raise Conflict("This device is switched off")
    key = _new_key()
    device.key_hash = hash_key(key)
    session.commit()
    return key


def _new_key() -> str:
    return secrets.token_urlsafe(32)
