from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import User
from app.services.errors import Conflict
from app.services.passwords import hash_password, password_matches


def register(session: Session, name: str, email: str, password: str) -> User:
    user = User(name=name, email=email, password_hash=hash_password(password))
    session.add(user)
    try:
        session.commit()
    except IntegrityError as error:
        # The email is the table's only rule that a checked request can break.
        session.rollback()
        raise Conflict("This email already has an account") from error
    return user


def find_by_login(session: Session, email: str, password: str) -> User | None:
    user = session.scalar(select(User).where(User.email == email))
    matches = password_matches(password, user.password_hash if user else None)
    return user if matches else None
