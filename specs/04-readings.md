# 04. Readings

**Purpose:** collect the two kinds of data: balance from the meter, kWh from the sensors.

## Balance: the backend asks the meter

- A job reads every meter every 15 minutes and saves the balance.
- If the meter does not answer within 5 seconds, log it and try again at the next run. One failing meter does not stop the others.
- Never save a guessed balance.
- Between two readings, a **fall is spending** and a **rise is a recharge**. Spending belongs to the time of the later reading.
- Known limit: if someone recharges between two readings, the spending in those 15 minutes is hidden inside the rise.

## Energy: the sensors send it

`POST /readings` with the header `X-Device-Key: <key>`:

```json
{"readings": [
  {"period_start": "2027-01-10T14:00:00Z", "kwh": 0.31},
  {"period_start": "2027-01-10T14:15:00Z", "kwh": 0.29}
]}
```

Reply:

```json
{"accepted": 2, "duplicates": 0}
```

- `kwh` is the energy used in the 15 minutes that begin at `period_start`.
- `period_start` is on a quarter hour, and the period has already ended.
- `kwh` is from 0 to 10 for one period.
- At most 100 readings in one request, so a sensor can catch up after losing its connection.
- Sending the same period again is safe: the first value stays and it counts as a duplicate.
- One bad reading refuses the whole request with `422`. A wrong key, or a device that is switched off, gives `401`.

## Without hardware

`scripts/fake_sensors.py` sends realistic readings for chosen devices through this same endpoint. An ESP32 can replace it later with no change to the backend.

The script and the simulator are separate, so in a demo the kWh and the EGP will not match exactly.

## Behaviour to know

The scheduler runs inside the backend, so run the backend as **one process**. Two would read every meter twice.

## Done when

- With the simulator running, a new balance is saved every 15 minutes.
- With it stopped, the backend stays up and saves nothing.
- Tests cover a fall, a rise, a duplicate, a bad key, and a future period.
