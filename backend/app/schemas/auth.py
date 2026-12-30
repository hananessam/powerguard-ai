from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
)

from app.schemas.types import Name

LowerCaseEmail = Annotated[EmailStr, AfterValidator(str.lower)]


class RegisterRequest(BaseModel):
    name: Name
    email: LowerCaseEmail
    password: SecretStr = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: LowerCaseEmail
    # No minimum here: a short password is simply a wrong one.
    password: SecretStr = Field(max_length=128)


class TokenReply(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserReply(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
