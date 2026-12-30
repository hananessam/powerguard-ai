# 00. Overview

PowerGuard AI helps people understand their electricity use, know when their prepaid balance will run out, and spot unusual use early. These specs cover the **backend, version 1**, tried on one floor.

## Parts

```
Meter simulator --balance (EGP)--> Backend API <--kWh-- Sensors (a script in v1, ESP32 later)
                                    |      |
                               PostgreSQL  AI module (Python package inside the backend)
                                    |
                               Flutter app (reads the API)
```

- **Backend:** one FastAPI app. It stores data, does the calculations and runs the scheduled jobs.
- **Meter simulator:** a separate small FastAPI program that stands in for the real meter.
- **AI module:** plain functions that the backend calls. It never reads the database itself.

## Stack

Python 3.12, FastAPI, SQLAlchemy, Alembic, PostgreSQL, APScheduler, pytest, Docker Compose.

## Terms

- **Site:** a home, a university or a student housing property.
- **Space:** a part of a site: building, floor or room.
- **Device:** one thing measured by one sensor, such as an AC or a whole room's circuit.
- **Meter:** the prepaid meter of a site. It gives a balance in EGP only.
- **Spending:** EGP taken from the balance. **Use:** kWh measured by sensors.

## Rules for every spec

- API paths start with `/api/v1`. Bodies are JSON.
- Times are stored and sent in UTC (`2027-01-10T14:00:00Z`). "Day", "week" and "month" mean Cairo time (`Africa/Cairo`). A week starts on Saturday.
- Money is EGP with 2 decimals; energy is kWh with 3. Both are sent as JSON numbers.
- An unknown value is `null`, never `0`.
- The API sends codes and numbers for alerts and advice; the app writes the text in Arabic or English.
- Errors use FastAPI's format: `{"detail": "..."}`.
- Secrets come from environment variables and are never committed.

## Not in version 1

The Flutter app, real meters, ESP32 firmware, smart device control, payments, subscriptions, push messages, staff roles, password reset by email.

## Files

1. [Data model](01-data-model.md)
2. [Login, sites and devices](02-auth-and-sites.md)
3. [Meter simulator](03-meter-simulator.md)
4. [Readings](04-readings.md)
5. [Dashboard and room costs](05-dashboard-and-billing.md)
6. [AI module](06-ai-module.md)
7. [Notifications](07-notifications.md)
8. [Build steps](08-build-steps.md)
