from datetime import datetime
from decimal import Decimal

import httpx
from pydantic import AwareDatetime, BaseModel, Field, ValidationError

TIMEOUT_SECONDS = 5


class MeterUnavailable(Exception):
    """The meter did not answer, or its answer cannot be trusted."""


class MeterBalance(BaseModel):
    external_id: str
    balance_egp: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    read_at: AwareDatetime


class MeterClient:
    """The only place that knows how to talk to a meter. Today that is the
    simulator; for real meters, only this class changes."""

    def __init__(
        self, base_url: str, transport: httpx.BaseTransport | None = None
    ) -> None:
        self._http = httpx.Client(
            base_url=base_url, timeout=TIMEOUT_SECONDS, transport=transport
        )

    def read_balance(self, external_id: str) -> tuple[Decimal, datetime]:
        path = httpx.URL(path=f"/meters/{external_id}/balance")
        try:
            response = self._http.get(path).raise_for_status()
            balance = MeterBalance.model_validate_json(response.content)
        except (httpx.HTTPError, ValidationError) as error:
            raise MeterUnavailable(type(error).__name__) from error
        if balance.external_id != external_id:
            raise MeterUnavailable("The answer is for another meter")
        return balance.balance_egp, balance.read_at

    def close(self) -> None:
        self._http.close()
