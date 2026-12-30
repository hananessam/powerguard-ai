"""How a simulated meter spends its balance. No web code and no database."""

import hashlib
from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo("Africa/Cairo")
EVENING_STARTS = 18
EVENING_WEIGHT = 2
# A day is 18 normal hours and 6 evening hours that each count twice.
WEIGHTS_IN_A_DAY = 18 + 6 * EVENING_WEIGHT
VARIATION = Decimal("0.1")

HOUR = timedelta(hours=1)
MICROSECOND = timedelta(microseconds=1)


@dataclass(frozen=True)
class Meter:
    """The last saved balance. The balance at any later time follows from it."""

    external_id: str
    balance_egp: Decimal
    daily_spend_egp: Decimal
    saved_at: datetime

    def balance_at(self, now: datetime) -> Decimal:
        """Not rounded, so that saving it does not change what comes later."""
        balance = self.balance_egp
        for start, end in _split_by_hour(self.saved_at, now):
            balance -= self._spent(start, end)
            if balance <= 0:
                return Decimal(0)
        return balance

    def recharged(self, amount_egp: Decimal, now: datetime) -> "Meter":
        balance = self.balance_at(now) + amount_egp
        return replace(self, balance_egp=balance, saved_at=now)

    def with_daily_spend(self, daily_spend_egp: Decimal, now: datetime) -> "Meter":
        return replace(
            self,
            balance_egp=self.balance_at(now),
            daily_spend_egp=daily_spend_egp,
            saved_at=now,
        )

    def _spent(self, start: datetime, end: datetime) -> Decimal:
        """Both times are in the same hour."""
        evening = start.astimezone(CAIRO).hour >= EVENING_STARTS
        weight = EVENING_WEIGHT if evening else 1
        full_hour = self.daily_spend_egp * weight / WEIGHTS_IN_A_DAY
        part = Decimal((end - start) // MICROSECOND) / (HOUR // MICROSECOND)
        return full_hour * part * (1 + _variation(self.external_id, start))


def to_piastres(egp: Decimal) -> Decimal:
    return egp.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _split_by_hour(
    start: datetime, end: datetime
) -> Iterator[tuple[datetime, datetime]]:
    while start < end:
        next_hour = _hour_of(start) + HOUR
        yield start, min(next_hour, end)
        start = next_hour


def _hour_of(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


def _variation(external_id: str, moment: datetime) -> Decimal:
    """From -10% to +10%, always the same for one meter and one hour."""
    text = f"{external_id}|{_hour_of(moment).isoformat()}"
    number = int.from_bytes(hashlib.sha256(text.encode()).digest()[:4])
    return VARIATION * (2 * Decimal(number) / (2**32 - 1) - 1)
