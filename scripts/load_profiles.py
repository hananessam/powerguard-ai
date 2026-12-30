"""Made-up but realistic use, for demos without hardware."""

from __future__ import annotations

import hashlib
from datetime import datetime
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo("Africa/Cairo")

# kWh in 15 minutes, for each hour of the day in Cairo, from 00:00 to 23:00.
PROFILES = {
    "ac": [0.25] * 6 + [0.05] * 6 + [0.2] * 6 + [0.35] * 6,
    "fridge": [0.03] * 24,
    "washer": [0.0] * 10 + [0.15] * 2 + [0.0] * 12,
    "lighting": [0.01] * 6 + [0.005] * 11 + [0.04] * 7,
    "room_circuit": [0.04] * 7 + [0.06] * 10 + [0.12] * 7,
    "other": [0.02] * 24,
}
VARIATION = 0.15


def kwh_for(device_type: str, seed: str, period_start: datetime) -> float:
    """The use of one device in one period: always the same for the same seed."""
    usual = PROFILES[device_type][period_start.astimezone(CAIRO).hour]
    digest = hashlib.sha256(f"{seed}|{period_start.isoformat()}".encode()).digest()
    part = int.from_bytes(digest[:4], "big") / (2**32 - 1)
    return round(usual * (1 + VARIATION * (2 * part - 1)), 3)
