from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    EmailStr,
    Field,
    SecretStr,
)

from app.schemas.types import Reply, ShortText

LowerCaseEmail = Annotated[EmailStr, AfterValidator(str.lower)]


class RegisterRequest(BaseModel):
    name: ShortText
    email: LowerCaseEmail
    password: SecretStr = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: LowerCaseEmail
    # No minimum here: a short password is simply a wrong one.
    password: SecretStr = Field(max_length=128)


class TokenReply(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserReply(Reply):
    id: int
    name: str
    email: str
