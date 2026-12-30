# 08. Build steps

One step at a time. A step is finished when its check passes and its tests are green.

1. **Setup:** folders, Docker Compose, database connection, `GET /health`.
   Check: `docker compose up` starts everything, and `/health` says the database is reachable.
2. **Login:** register, login, `GET /me` ([02](02-auth-and-sites.md)).
   Check: `/me` works with a token and gives `401` without one.
3. **Sites, spaces, devices, meters** ([01](01-data-model.md), [02](02-auth-and-sites.md)).
   Check: a floor with two rooms can be set up, and a second user cannot see it.
4. **Meter simulator** ([03](03-meter-simulator.md)).
   Check: the balance falls with time and rises after a recharge.
5. **Readings:** the 15-minute job, the sensor endpoint, `fake_sensors.py` ([04](04-readings.md)).
   Check: both kinds of readings arrive in the database.
6. **Demo data:** `scripts/seed_demo.py` makes a user, a floor and 30 days of readings.
   Check: the later steps have enough data to show. It refuses to run if the demo user already exists.
7. **Dashboard and room costs** ([05](05-dashboard-and-billing.md)).
   Check: the numbers match a small example worked out by hand.
8. **AI module** ([06](06-ai-module.md)).
   Check: the forecast works on the demo data, and a sudden rise is found.
9. **Notifications** ([07](07-notifications.md)).
   Check: one alert for each problem, with no repeats.
10. **Hand-off:** a README with setup steps, and a full demo run.
    Check: a teammate can start it from the README alone.

Flutter work can start after step 3, from the API page at `/docs`. The AI team can start at any time, because their functions need no database.

## Folders

```
backend/
  app/
    main.py, config.py, database.py, tariff.json
    models/     tables
    schemas/    request and reply shapes
    routes/     endpoints: thin, no calculations
    services/   calculations and rules
    ai/         forecast, anomalies, advice
    jobs/       scheduled work
  migrations/
  tests/
simulator/
scripts/        fake_sensors.py, seed_demo.py
specs/
docker-compose.yml
.env.example
```

## Tests

- Tests use a separate PostgreSQL database, never the development one.
- Each step tests its rules, its main error, and that another user is refused.
- Tests do not wait for real time: the current time is passed in.

## Before a demo

- Put the official electricity prices in `tariff.json`.
- Run the demo once from an empty database.
