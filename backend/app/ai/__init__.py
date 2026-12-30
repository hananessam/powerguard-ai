"""Forecasts, warnings and advice from plain data: no database and no web code.

Version 1 uses averages and rules. To swap in a trained model, keep the function's
name, input and output. It must beat the simple average on data that it was not
trained on.
"""

from app.ai.advice import DeviceUse, Recommendation, SiteSummary, recommend
from app.ai.anomalies import Anomaly, HourlyValue, detect_anomalies
from app.ai.forecast import (
    DailyValue,
    Forecast,
    ForecastStatus,
    days_left,
    forecast,
)

__all__ = [
    "Anomaly",
    "DailyValue",
    "DeviceUse",
    "Forecast",
    "ForecastStatus",
    "HourlyValue",
    "Recommendation",
    "SiteSummary",
    "days_left",
    "detect_anomalies",
    "forecast",
    "recommend",
]
