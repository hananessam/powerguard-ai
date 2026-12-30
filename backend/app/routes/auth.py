from fastapi import APIRouter, HTTPException, status

from app.clock import NowDep
from app.config import get_settings
from app.database import SessionDep
from app.models import User
from app.routes.dependencies import CurrentUser
from app.schemas.auth import LoginRequest, RegisterRequest, TokenReply, UserReply
from app.services import accounts
from app.services.tokens import create_token

router = APIRouter(tags=["login"])


@router.post(
    "/auth/register", status_code=status.HTTP_201_CREATED, response_model=UserReply
)
def register(body: RegisterRequest, session: SessionDep) -> User:
    try:
        return accounts.register(
            session, body.name, body.email, body.password.get_secret_value()
        )
    except accounts.EmailAlreadyUsed:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This email already has an account"
        ) from None


@router.post("/auth/login")
def login(body: LoginRequest, session: SessionDep, now: NowDep) -> TokenReply:
    user = accounts.find_by_login(
        session, body.email, body.password.get_secret_value()
    )
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    secret = get_settings().jwt_secret.get_secret_value()
    return TokenReply(access_token=create_token(user.id, secret, now))


@router.get("/me", response_model=UserReply)
def me(user: CurrentUser) -> User:
    return user
