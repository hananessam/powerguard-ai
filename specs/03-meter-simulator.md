# 03. Meter simulator

**Purpose:** stand in for the real prepaid meter, because we have no access to real ones yet. It is a separate program in `simulator/`, on port 8001, with its own small SQLite file.

## Rules

- It reports **only the balance**. Spending, forecasts and alerts are the backend's job.
- Each meter has a `daily_spend_egp`: how much it uses on a normal day.
- The balance falls with time. Evening hours (18:00 to 24:00, Cairo) use twice as much as other hours, and each hour varies by up to 10%.
- The variation depends on the meter and the hour, so the same moment always gives the same balance.
- The balance is worked out when someone asks for it, from the last saved balance and time. No background job is needed.
- The balance never goes below 0.
- A recharge or a new daily spend first saves the current balance, so the past does not change.

## Endpoints

- `POST /meters`: `{"external_id": "SIM-001", "balance_egp": 200, "daily_spend_egp": 25}`
- `GET /meters/{external_id}/balance`
- `POST /meters/{external_id}/recharge`: `{"amount_egp": 100}`
- `PATCH /meters/{external_id}`: `{"daily_spend_egp": 60}`, to show a sudden rise in a demo

Balance reply:

```json
{"external_id": "SIM-001", "balance_egp": 148.25, "read_at": "2027-01-10T14:00:00Z"}
```

An unknown meter gives `404`. An amount of 0 or less gives `422`.

## Behaviour to know

- It has no login, so it runs on the local machine only and is never put online.
- The backend reaches it through **one class**, `MeterClient`. When real meters are allowed, only that class changes.

## Done when

- Over 24 simulated hours the balance falls by about `daily_spend_egp` (within 10%).
- Two reads of the same moment give the same balance.
- The balance stops at 0, and a recharge raises it by exactly the amount.
