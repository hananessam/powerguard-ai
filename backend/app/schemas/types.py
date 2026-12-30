from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, StringConstraints

# PostgreSQL cannot store the null character in text.
ShortText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^\x00]+$"
    ),
]

# The range of the id columns: a number outside it would fail in the database.
Id = Annotated[int, Field(ge=1, le=2**31 - 1)]

# Exact in the code, a plain number in JSON.
Egp = Annotated[
    Decimal,
    Field(max_digits=10, decimal_places=2),
    PlainSerializer(float, return_type=float, when_used="json"),
]

Kwh = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]
Percent = Kwh


class Reply(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Changes(BaseModel):
    """The body of a PATCH: only the fields that were sent are changed.

    Fields default to None but do not accept it, unless their type says so.
    A field that cannot be edited is refused instead of quietly ignored.
    """

    model_config = ConfigDict(extra="forbid")

    def sent(self) -> dict[str, object]:
        return self.model_dump(exclude_unset=True)
