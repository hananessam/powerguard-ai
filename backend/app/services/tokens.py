from datetime import UTC, datetime, timedelta

import jwt

ALGORITHM = "HS256"
LIFETIME = timedelta(hours=24)


class InvalidToken(Exception):
    pass


def create_token(user_id: int, secret: str, now: datetime) -> str:
    claims = {"sub": str(user_id), "iat": now, "exp": now + LIFETIME}
    return jwt.encode(claims, secret, algorithm=ALGORITHM)


def read_token(token: str, secret: str, now: datetime) -> int:
    """The user id in the token."""
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[ALGORITHM],
            # The times are checked below against `now`, not the real clock.
            options={
                "require": ["sub", "exp"],
                "verify_exp": False,
                "verify_iat": False,
            },
        )
        user_id = int(claims["sub"])
        expires_at = datetime.fromtimestamp(claims["exp"], UTC)
    except (jwt.InvalidTokenError, ValueError, TypeError) as error:
        raise InvalidToken from error
    if now >= expires_at:
        raise InvalidToken
    return user_id
