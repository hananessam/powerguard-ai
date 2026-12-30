# 01. Data model

Every table has an `id` and a `created_at`.

- **users:** `name`, `email` (unique, lower case), `password_hash`
- **sites:** `owner_id`, `name`, `type` (`home`, `university`, `student_housing`)
- **spaces:** `site_id`, `parent_id` (empty at the top), `name`, `kind` (`building`, `floor`, `room`)
- **devices:** `space_id`, `name`, `type` (`ac`, `fridge`, `washer`, `lighting`, `room_circuit`, `other`), `key_hash`, `is_active`
- **meters:** `site_id` (unique), `external_id` (unique), `low_balance_egp` (default 50)
- **balance_readings:** `meter_id`, `balance_egp`, `read_at`
- **energy_readings:** `device_id`, `period_start`, `kwh`
- **notifications:** `site_id`, `device_id` (optional), `type`, `data` (JSON), `read_at` (empty while unread)

```
user 1--* site 1--* space 1--* device 1--* energy_reading
               |      \--* space (child)
               |--0..1 meter 1--* balance_reading
               \--* notification
```

## Rules

- `balance_egp` is `NUMERIC(10,2)` and `kwh` is `NUMERIC(10,3)`; never floats.
- A child space belongs to the same site as its parent.
- One energy reading per device and period: unique (`device_id`, `period_start`).
- One balance reading per meter and time: unique (`meter_id`, `read_at`).
- These unique pairs are also the indexes that time queries use.
- Totals are calculated from readings, not stored. This is fast enough for one floor.
- Deleting a site deletes everything under it.

## Done when

- `alembic upgrade head` builds an empty database, and `alembic downgrade base` removes it.
- A test shows that a duplicate reading is refused by the database.
