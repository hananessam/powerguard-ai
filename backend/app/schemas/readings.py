from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BaseModel, Field


def _quarter_hour(moment: datetime) -> datetime:
    try:
        moment = moment.astimezone(UTC)
    except OverflowError:
        raise ValueError("The time is out of range") from None
    if moment.minute % 15 or moment.second or moment.microsecond:
        raise ValueError("The time must be on a quarter hour")
    return moment


def _three_decimals(kwh: Decimal) -> Decimal:
    """Rounded, not refused: a small board may send 0.31 as 0.310000002."""
    return kwh.quantize(Decimal("0.001"))


class EnergyReadingRequest(BaseModel):
    period_start: Annotated[AwareDatetime, AfterValidator(_quarter_hour)]
    kwh: Annotated[Decimal, Field(ge=0, le=10), AfterValidator(_three_decimals)]


class ReadingsRequest(BaseModel):
    readings: list[EnergyReadingRequest] = Field(min_length=1, max_length=100)


class ReadingsReply(BaseModel):
    accepted: int
    duplicates: int
