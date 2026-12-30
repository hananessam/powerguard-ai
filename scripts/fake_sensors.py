"""Sends made-up readings through the real sensor endpoint, in place of an ESP32.

    python3 scripts/fake_sensors.py --device ac=KEY --device fridge=KEY

Each device is its type and the key that the API showed once. It first sends the
last hour, then a new reading every 15 minutes until you press Ctrl+C.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from load_profiles import PROFILES, kwh_for

PERIOD = timedelta(minutes=15)
MOST_IN_ONE_REQUEST = 100


@dataclass
class Sensor:
    device_type: str
    key: str
    next_period: datetime

    def send_due(self, url: str, now: datetime) -> None:
        """Sends every period that has ended. After a failure the same periods are
        sent again next time, which is safe."""
        due = periods_between(self.next_period, now)
        for first in range(0, len(due), MOST_IN_ONE_REQUEST):
            periods = due[first : first + MOST_IN_ONE_REQUEST]
            reply = post_readings(url, self.key, self.readings(periods))
            self.next_period = periods[-1] + PERIOD
            print(f"{self.device_type}: {reply}", flush=True)

    def readings(self, periods: list[datetime]) -> list[dict]:
        return [
            {
                "period_start": period.isoformat(),
                "kwh": kwh_for(self.device_type, self.key, period),
            }
            for period in periods
        ]


def quarter_hour(moment: datetime) -> datetime:
    """The quarter hour that `moment` is in."""
    return moment.replace(minute=moment.minute // 15 * 15, second=0, microsecond=0)


def periods_between(first: datetime, now: datetime) -> list[datetime]:
    """The periods from `first` that have already ended."""
    count = (now - first) // PERIOD
    return [first + PERIOD * number for number in range(count)]


def post_readings(url: str, key: str, readings: list[dict]) -> dict:
    request = urllib.request.Request(
        f"{url}/api/v1/readings",
        data=json.dumps({"readings": readings}).encode(),
        headers={"Content-Type": "application/json", "X-Device-Key": key},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def device_argument(text: str) -> tuple[str, str]:
    device_type, _, key = text.partition("=")
    if device_type not in PROFILES or not key:
        raise argparse.ArgumentTypeError(
            f"use TYPE=KEY, where TYPE is one of: {', '.join(PROFILES)}"
        )
    return device_type, key


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--device", action="append", required=True, type=device_argument
    )
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--past-hours", type=int, default=1, help="sent at the start")
    parser.add_argument("--once", action="store_true", help="stop after the start")
    options = parser.parse_args()

    start = quarter_hour(datetime.now(timezone.utc))
    first = start - timedelta(hours=options.past_hours)
    sensors = [Sensor(kind, key, first) for kind, key in options.device]
    while True:
        failed = False
        for sensor in sensors:
            try:
                sensor.send_due(options.url, datetime.now(timezone.utc))
            except (urllib.error.URLError, TimeoutError) as error:
                failed = True
                print(f"{sensor.device_type}: not sent: {error}", flush=True)
        if options.once:
            raise SystemExit(1 if failed else 0)
        now = datetime.now(timezone.utc)
        # A few seconds late, so that the period has surely ended.
        wait = quarter_hour(now) + PERIOD + timedelta(seconds=5) - now
        time.sleep(wait.total_seconds())


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
