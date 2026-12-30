# 07. Notifications

**Purpose:** warn the person before there is a problem, without repeating the same alert.

## Types

- **`low_balance`:** the balance is below the meter's `low_balance_egp`. Data: `balance_egp`
- **`running_out_soon`:** 2 days or fewer left. Data: `days_left`, `balance_egp`
- **`unusual_use`:** the AI module found an unusual hour. Data: `hour_start`, `kwh`, `usual_kwh`

## Rules

- The two balance alerts are checked after each saved balance reading.
- Unusual use is checked every hour at 20 minutes past, for the hour that just ended, so late sensors have time to report.
- `low_balance` and `running_out_soon` are each sent **once until the next recharge**.
- `unusual_use` is sent at most once a day for each device, and once a day for the whole site.
- If a device and the whole site are unusual in the same hour, send only the device's alert.
- No alert is made from missing data.

## Endpoints

- `GET /notifications?unread=true&limit=20&before_id=100`: newest first, for all of the person's sites
- `POST /notifications/{id}/read`
- `POST /notifications/read-all`

```json
{"items": [{
  "id": 91, "site_id": 1, "device_id": null, "type": "running_out_soon",
  "data": {"days_left": 1.8, "balance_egp": 45.0},
  "created_at": "2027-01-10T14:00:05Z", "read_at": null
}]}
```

The app asks for new notifications when it opens and while it is on screen. Version 1 cannot alert a closed app; that needs push messages (Firebase Cloud Messaging) later.

## Done when

- A balance that keeps falling gives one `low_balance` alert, not one every 15 minutes.
- After a recharge and a new fall, it gives a second one.
- A person cannot read or mark another person's notifications (`404`).
