from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def password_matches(password: str, password_hash: str | None) -> bool:
    """With no hash (unknown email) it does the same work, so the time taken
    does not tell which emails have an account."""
    try:
        _hasher.verify(password_hash or _unused_hash(), password)
    except VerifyMismatchError:
        return False
    return password_hash is not None


@lru_cache
def _unused_hash() -> str:
    return _hasher.hash("no account has this hash")
