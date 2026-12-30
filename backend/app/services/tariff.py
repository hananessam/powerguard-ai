from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from typing import Self

from pydantic import BaseModel, Field, model_validator

TARIFF_FILE = Path(__file__).resolve().parents[1] / "tariff.json"


class Tier(BaseModel):
    """The price of the kWh above the tier before, up to `up_to_kwh`."""

    up_to_kwh: Decimal | None = Field(gt=0)
    egp_per_kwh: Decimal = Field(ge=0)


class Tariff(BaseModel):
    checked_on: date | None
    tiers: list[Tier] = Field(min_length=1)

    @model_validator(mode="after")
    def tiers_rise_and_the_last_has_no_limit(self) -> Self:
        *limited, last = [tier.up_to_kwh for tier in self.tiers]
        if last is not None or None in limited:
            raise ValueError("Only the last tier must have no limit")
        if any(low >= high for low, high in pairwise(limited)):
            raise ValueError("The limits of the tiers must rise")
        return self

    def cost(self, kwh: Decimal) -> Decimal:
        total = Decimal(0)
        below = Decimal(0)
        for tier in self.tiers:
            top = kwh if tier.up_to_kwh is None else min(kwh, tier.up_to_kwh)
            total += max(top - below, Decimal(0)) * tier.egp_per_kwh
            below = top
        return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@lru_cache
def get_tariff() -> Tariff:
    return Tariff.model_validate_json(TARIFF_FILE.read_bytes())
