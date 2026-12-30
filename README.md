# PowerGuard AI

PowerGuard AI helps people understand their electricity use, know when their prepaid balance will run out, and spot unusual use early.

This repository is the **backend, version 1**: the API, a simulator that stands in for the real meter, and scripts that stand in for the sensors. The plan and the rules are in [specs/00-overview.md](specs/00-overview.md).

## Start it

You need [Docker](https://docs.docker.com/get-docker/) with Docker Compose, running. Ports 5432, 8000 and 8001 must be free.

1. Make your settings file:

   ```bash
   cp .env.example .env
   ```

2. Open `.env` and fill in two values. Never commit this file.
   - `POSTGRES_PASSWORD`: any password. Choose it before the first start, because the database keeps the first one.
   - `JWT_SECRET`: at least 32 characters. This makes a good one:

     ```bash
     openssl rand -hex 32
     ```

3. Start everything:

   ```bash
   docker compose up -d --build
   ```

4. Check it. The reply is `{"status":"ok","database":"reachable"}`:

   ```bash
   curl http://localhost:8000/health
   ```

What is running:

- **API:** <http://localhost:8000/docs>, a page where you can try every endpoint
- **Meter simulator:** <http://localhost:8001/docs>
- **PostgreSQL:** port 5432

All three are open to your own machine only. `docker compose down` stops them and keeps the data.

## Try the demo

Make a demo account with a floor, two rooms, four devices and 30 days of readings:

```bash
docker compose exec backend python /scripts/seed_demo.py
```

It prints the login, the id of the demo's meter, and a command with the device keys. **Keep that output:** the keys are not shown again. The password is public, so never run this script on a server that is online.

To show the demo to other people, follow the [demo guide](docs/demo.md).

### Look around

1. Open <http://localhost:8000/docs>, find `POST /api/v1/auth/login` and send the demo's email and password.
2. Copy the `access_token` from the reply, press **Authorize** at the top, and paste it.
3. Get the site's id from `GET /api/v1/sites`, and use it in:
   - `/dashboard`: the balance, the days left, spending and use
   - `/usage` and `/usage/breakdown`: the charts, and where the energy goes
   - `/room-costs`: what each room should pay
   - `/forecast`, `/anomalies` and `/recommendations`: the AI module
4. `GET /api/v1/notifications` has one alert: the AC used far more than usual in the last full hour before the demo was made.

### Keep it moving

The sensors: run the command that the script printed. It needs Python 3.9 or newer, and sends a reading every 15 minutes until you press Ctrl+C.

The balance: the backend reads the meter at every quarter hour (:00, :15, :30, :45). To see a low balance alert, make the demo's meter spend quickly, and wait for the next quarter hour. Use the meter id that the script printed:

```bash
curl -X PATCH http://localhost:8001/meters/METER_ID -H "Content-Type: application/json" -d '{"daily_spend_egp": 20000}'
```

Then recharge it. The alerts can come again only after a recharge:

```bash
curl -X POST http://localhost:8001/meters/METER_ID/recharge -H "Content-Type: application/json" -d '{"amount_egp": 300}'
```

### Start again

The demo script refuses to run twice. This **deletes all local data**, the database and the simulator's meters:

```bash
docker compose down --volumes
```

Then start again from step 3 above.

## Before you show it to anyone

- The prices in [backend/app/tariff.json](backend/app/tariff.json) are **made up**. Put in the official electricity prices and set `checked_on`. Check too whether the official rules have a fixed fee, or lower tiers that are lost at high use: then the calculation must change.
- Make new demo data on the same day. The unusual use is shown for 24 hours only.
- The demo's readings are made up. They do not show how good the forecast is in a real home.

## Work on the code

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.12 and the packages by itself.

Run the backend tests with the database running. They use their own database, `powerguard_test`, and never the development one. Do not run them twice at the same time.

```bash
cd backend
uv run pytest
```

The tests of the AI module and of the simulator need no database:

```bash
(cd backend && uv run pytest tests/ai)
(cd simulator && uv run pytest)
```

After you change a table in `backend/app/models/`, make a migration and read it before you commit it. The backend runs new migrations when it starts.

```bash
cd backend
uv run alembic revision --autogenerate --rev-id 0005 -m "what changes"
```

After any change in the code, `docker compose up -d --build` puts it in the running containers.

### Where things are

- `backend/app/routes/`: the endpoints, with no calculations
- `backend/app/services/`: the calculations and the rules
- `backend/app/ai/`: forecast, unusual use and advice, as plain functions. A trained model can replace one: see [specs/06-ai-module.md](specs/06-ai-module.md)
- `backend/app/jobs/`: the work done on a schedule
- `simulator/`: the stand-in for the meter
- `scripts/`: the demo data and the made-up sensors

Run the backend as **one process**. The scheduler is inside it, so two would read every meter twice.

## If something is wrong

- **`copy .env.example to .env`:** the `.env` file is missing, or a value in it is empty.
- **The backend stops at the start:** see why with `docker compose logs backend`. A `jwt_secret` error means that `JWT_SECRET` is shorter than 32 characters.
- **`password authentication failed`:** the password in `.env` changed after the first start. Put the old one back, or delete the local data as in "Start again".
- **`port is already allocated`:** another program uses 5432, 8000 or 8001. For the database you can set `POSTGRES_PORT` in `.env`.
- **The balance does not change:** see `docker compose logs backend`. A meter that does not answer is asked again at the next quarter hour.
