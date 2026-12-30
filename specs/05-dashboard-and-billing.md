# 05. Dashboard and room costs

**Purpose:** show the state of a site at a glance, where the energy goes, and what each room should pay.

## Endpoints

### `GET /sites/{id}/dashboard`

```json
{
  "balance": {"egp": 148.25, "read_at": "2027-01-10T14:00:00Z", "is_stale": false},
  "days_left": 5.9,
  "spending_egp": {"today": 14.5, "week": 52.0, "month": 240.75},
  "use_kwh": {"today": 9.2, "week": 31.4, "month": 128.9},
  "unread_notifications": 2
}
```

- `is_stale` is true when the last balance is more than 1 hour old. The app must show that time.
- Without a meter, `balance`, `days_left` and `spending_egp` are `null`. Without readings from sensors, `use_kwh` is `null`.
- `days_left` comes from the [AI module](06-ai-module.md).

### `GET /sites/{id}/usage?from=2027-01-01&to=2027-01-07&group_by=day`

For the charts. `group_by` is `hour` or `day`; both dates are included; at most 92 days, or 7 for `hour`.

```json
{"points": [{"start": "2026-12-31T22:00:00Z", "kwh": 11.2, "spending_egp": 24.1}]}
```

A point with no data is sent with `null`, so the chart shows a gap.

### `GET /sites/{id}/usage/breakdown?by=space&from=...&to=...`

`by` is `space` or `device`, and the dates follow the same rules. A space includes everything inside it, so a floor is the sum of its rooms: do not add a parent to its children.

```json
{"items": [{"id": 3, "name": "Room 1", "parent_id": 2, "kwh": 40.2, "percent": 31.2}]}
```

### `GET /sites/{id}/room-costs?month=2027-01`

For student housing: each room pays for what it used.

```json
{
  "month": "2027-01", "is_final": false,
  "total_kwh": 128.9, "total_egp": 157.8,
  "rooms": [{"space_id": 3, "name": "Room 1", "kwh": 40.2, "egp": 49.21}]
}
```

1. Add the month's measured kWh of all the site's rooms.
2. Work out the cost of that total from the tariff.
3. Share it: `room cost = total cost x room kWh / total kWh`.
4. Round to 2 decimals and give any leftover piastres to the room with the highest use, so the rooms add up to the total.

- Sharing the total is fair: the price tiers apply to the whole meter, not to each room.
- `is_final` is false until the month ends.
- This is an **estimate from the tariff**, not the money taken from the meter. Use outside rooms, such as a corridor, is left out.

## Tariff

Prices are in `backend/app/tariff.json`:

```json
{"checked_on": null, "tiers": [
  {"up_to_kwh": 100, "egp_per_kwh": 1.0},
  {"up_to_kwh": null, "egp_per_kwh": 2.0}
]}
```

**These numbers are made up.** Before any demo, replace them with the official Egyptian prices and set `checked_on`. Also check whether the official rules have more than simple tiers, such as a fixed fee or lower tiers that are lost at high use; if so, the calculation must change.

## Done when

- With the example tariff, 150 kWh costs 200 EGP (100 x 1 + 50 x 2).
- Room costs add up exactly to the total, including a case that needs rounding.
- A site with no meter and a site with no sensors both load without an error.
- Tests cover a reading just before and just after midnight in Cairo.
