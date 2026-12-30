from dataclasses import dataclass
from decimal import Decimal

RECHARGE_SOON_DAYS = 3
TOP_CONSUMER_PERCENT = 40
FEWEST_DEVICES = 2
RISING_PERCENT = 25


@dataclass(frozen=True)
class DeviceUse:
    """`None` for a week with too many missing readings to be compared."""

    device_id: int
    type: str
    last_7_days_kwh: Decimal | None
    week_before_kwh: Decimal | None


@dataclass(frozen=True)
class SiteSummary:
    """`devices` are the ones in use; `last_7_days_kwh` is of the whole site."""

    days_left: float | None
    last_7_days_kwh: Decimal
    devices: list[DeviceUse]


@dataclass(frozen=True)
class Recommendation:
    """The app writes the text, in Arabic or English, from the code and the data."""

    code: str
    data: dict[str, int | float]


def recommend(summary: SiteSummary) -> list[Recommendation]:
    advice = []
    if summary.days_left is not None and summary.days_left <= RECHARGE_SOON_DAYS:
        data = {"days_left": summary.days_left}
        advice.append(Recommendation("recharge_soon", data))
    advice += _top_consumer(summary)
    advice += _rising(summary.devices)
    return advice


def _top_consumer(summary: SiteSummary) -> list[Recommendation]:
    measured = [d for d in summary.devices if d.last_7_days_kwh is not None]
    if len(summary.devices) < FEWEST_DEVICES or not measured:
        return []
    top = max(measured, key=lambda device: device.last_7_days_kwh)
    if top.last_7_days_kwh * 100 <= summary.last_7_days_kwh * TOP_CONSUMER_PERCENT:
        return []
    percent = _percent(top.last_7_days_kwh, summary.last_7_days_kwh)
    code = "reduce_ac_hours" if top.type == "ac" else "top_consumer"
    return [Recommendation(code, {"device_id": top.device_id, "percent": percent})]


def _rising(devices: list[DeviceUse]) -> list[Recommendation]:
    advice = []
    for device in devices:
        now, before = device.last_7_days_kwh, device.week_before_kwh
        if now is None or not before:
            continue
        if (now - before) * 100 >= before * RISING_PERCENT:
            data = {
                "device_id": device.device_id,
                "percent": _percent(now - before, before),
            }
            advice.append(Recommendation("device_use_rising", data))
    return advice


def _percent(part: Decimal, whole: Decimal) -> float:
    return round(float(part * 100 / whole), 1)
