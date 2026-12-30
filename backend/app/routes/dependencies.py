from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.clock import NowDep
from app.config import get_settings
from app.database import SessionDep
from app.models import User
from app.services.tokens import InvalidToken, read_token

_bearer = HTTPBearer(auto_error=False)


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
