from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer

from app.clock import NowDep
from app.config import get_settings
from app.database import SessionDep
from app.models import Device, Meter, Notification, Site, Space, User
from app.schemas.types import Id
from app.services import devices, ownership
from app.services.tokens import InvalidToken, read_token

_bearer = HTTPBearer(auto_error=False)
_device_key = APIKeyHeader(name="X-Device-Key", auto_error=False)


def get_current_user(
    session: SessionDep,
    now: NowDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    refused = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Not signed in, or the sign-in has expired",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise refused
    secret = get_settings().jwt_secret.get_secret_value()
    try:
        user_id = read_token(credentials.credentials, secret, now)
    except InvalidToken:
        raise refused from None
    user = session.get(User, user_id)
    if user is None:
        raise refused
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_owned_site(site_id: Id, user: CurrentUser, session: SessionDep) -> Site:
    return ownership.find_site(session, user, site_id)


def get_owned_space(space_id: Id, user: CurrentUser, session: SessionDep) -> Space:
    return ownership.find_space(session, user, space_id)


def get_owned_device(device_id: Id, user: CurrentUser, session: SessionDep) -> Device:
    return ownership.find_device(session, user, device_id)


def get_owned_meter(site_id: Id, user: CurrentUser, session: SessionDep) -> Meter:
    return ownership.find_meter(session, user, site_id)


def get_owned_notification(
    notification_id: Id, user: CurrentUser, session: SessionDep
) -> Notification:
    return ownership.find_notification(session, user, notification_id)


OwnedSite = Annotated[Site, Depends(get_owned_site)]
OwnedSpace = Annotated[Space, Depends(get_owned_space)]
OwnedDevice = Annotated[Device, Depends(get_owned_device)]
OwnedMeter = Annotated[Meter, Depends(get_owned_meter)]
OwnedNotification = Annotated[Notification, Depends(get_owned_notification)]


def get_sending_device(
    session: SessionDep, key: Annotated[str | None, Depends(_device_key)]
) -> Device:
    device = devices.find_by_key(session, key) if key else None
    if device is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Wrong device key, or a device switched off"
        )
    return device


SendingDevice = Annotated[Device, Depends(get_sending_device)]
