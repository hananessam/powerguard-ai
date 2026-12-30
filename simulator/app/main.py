"""Stands in for the real prepaid meter. It has no login: never put it online."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, PlainSerializer

from app.meter import Meter, to_piastres
from app.store import MeterExists, MeterNotFound, MeterStore, open_store

# Exact in the code, a plain number in JSON.
Egp = Annotated[
    Decimal,
    Field(max_digits=8, decimal_places=2),
    PlainSerializer(float, return_type=float, when_used="json"),
]
ZeroOrMore = Annotated[Egp, Field(ge=0)]
AboveZero = Annotated[Egp, Field(gt=0)]


class NewMeter(BaseModel):
    # It becomes a part of the address, so only characters that are safe there.
    external_id: str = Field(max_length=100, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    balance_egp: ZeroOrMore
    daily_spend_egp: ZeroOrMore


class Recharge(BaseModel):
    amount_egp: AboveZero


class NewDailySpend(BaseModel):
    daily_spend_egp: ZeroOrMore


class BalanceReply(BaseModel):
    external_id: str
    balance_egp: Annotated[Decimal, PlainSerializer(float, return_type=float)]
    read_at: datetime


def get_now() -> datetime:
    """A dependency, so that tests can pass their own time."""
    return datetime.now(UTC).replace(microsecond=0)


NowDep = Annotated[datetime, Depends(get_now)]
# "function": the change is saved before the reply is sent, not after it.
StoreDep = Annotated[MeterStore, Depends(open_store, scope="function")]

app = FastAPI(title="PowerGuard meter simulator")


@app.exception_handler(MeterNotFound)
async def meter_not_found(request: Request, error: MeterNotFound) -> JSONResponse:
    return JSONResponse({"detail": "Meter not found"}, status.HTTP_404_NOT_FOUND)


@app.post("/meters", status_code=status.HTTP_201_CREATED)
def add_meter(body: NewMeter, store: StoreDep, now: NowDep) -> BalanceReply:
    meter = Meter(body.external_id, body.balance_egp, body.daily_spend_egp, now)
    try:
        store.add(meter)
    except MeterExists:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This meter already exists"
        ) from None
    return _balance(meter, now)


@app.get("/meters/{external_id}/balance")
def get_balance(external_id: str, store: StoreDep, now: NowDep) -> BalanceReply:
    return _balance(store.get(external_id), now)


@app.post("/meters/{external_id}/recharge")
def recharge(
    external_id: str, body: Recharge, store: StoreDep, now: NowDep
) -> BalanceReply:
    meter = store.get(external_id).recharged(body.amount_egp, now)
    store.save(meter)
    return _balance(meter, now)


@app.patch("/meters/{external_id}")
def change_daily_spend(
    external_id: str, body: NewDailySpend, store: StoreDep, now: NowDep
) -> BalanceReply:
    meter = store.get(external_id).with_daily_spend(body.daily_spend_egp, now)
    store.save(meter)
    return _balance(meter, now)


def _balance(meter: Meter, now: datetime) -> BalanceReply:
    return BalanceReply(
        external_id=meter.external_id,
        balance_egp=to_piastres(meter.balance_at(now)),
        read_at=now,
    )
