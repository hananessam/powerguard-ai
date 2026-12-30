# 06. AI module

**Purpose:** turn readings into a forecast, a warning and advice. Version 1 uses averages and rules, so the app works from the first day. The AI team can then replace them with trained models.

## How it fits

The code is in `backend/app/ai/`. The functions receive plain data and return plain data, with no database and no web code, so they can be tried in a notebook. The backend prepares the data and calls them.

```python
forecast(daily: list[DailyValue], days: int) -> Forecast
days_left(balance_egp: Decimal, daily_spending: list[DailyValue]) -> float | None
detect_anomalies(hourly: list[HourlyValue]) -> list[Anomaly]
recommend(summary: SiteSummary) -> list[Recommendation]
```

**To swap in a model:** keep the function's name, input and output. A new model must beat the simple average on data that it was not trained on. Results on simulated data do not prove it works in real homes.

## Rules in version 1

**Forecast**
- The daily average of the last 14 complete days, multiplied by the number of days.
- A complete day has data in at least 20 of its 24 hours. Today is never included.
- Fewer than 3 complete days: `status` is `not_enough_data` and the values are `null`.

**Days left**
- Balance divided by the average daily spending of the last 7 complete days.
- `null` with fewer than 3 complete days, or when spending is 0.

**Unusual use**
- Compare one hour with the same hour of the day in the past 14 days. At least 7 past values are needed.
- It is unusual when it is **all** of these: over 1.5 times the average, over the average plus 2 standard deviations, and at least 0.2 kWh above the average.
- Use only hours with all four 15-minute readings.
- Check each device, and also the whole site. The site check uses only hours when every active device reported, so adding a device does not cause a false alert.
- It needs sensors. A home with only a meter gets no unusual-use alerts in version 1.

**Advice**
- `recharge_soon`: 3 days or fewer left
- `top_consumer`: one device used over 40% of the last 7 days' kWh, on a site with at least 2 devices
- `device_use_rising`: a device used at least 25% more than in the 7 days before
- `reduce_ac_hours`: the top consumer is an AC; this replaces `top_consumer`

## Endpoints

`GET /sites/{id}/forecast`

```json
{
  "days_left": 5.9,
  "spending_egp": {"status": "ok", "next_day": 25.1, "next_7_days": 175.7, "next_30_days": 753.0},
  "use_kwh": {"status": "not_enough_data", "next_day": null, "next_7_days": null, "next_30_days": null}
}
```

`GET /sites/{id}/anomalies`: the last 24 hours. `device_id` is `null` for the whole site.

```json
{"items": [{"device_id": 7, "hour_start": "2027-01-10T14:00:00Z", "kwh": 7.0, "usual_kwh": 3.0}]}
```

`GET /sites/{id}/recommendations`

```json
{"items": [{"code": "reduce_ac_hours", "data": {"device_id": 7, "percent": 52.0}}]}
```

## Done when

- The case from our idea is found: usually about 3 kWh, now 7.
- Tests cover: normal use, too few days, zero spending, and a missing hour.
- The tests of this module run without a database.
