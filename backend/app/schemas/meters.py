from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field

from app.schemas.types import Changes, Egp, Reply, ShortText

LowBalance = Annotated[Egp, Field(ge=0)]


class MeterRequest(BaseModel):
    external_id: ShortText
    low_balance_egp: LowBalance = Decimal(50)


class MeterChanges(Changes):
    low_balance_egp: LowBalance = None


class MeterReply(Reply):
    id: int
    external_id: str
    low_balance_egp: Egp
