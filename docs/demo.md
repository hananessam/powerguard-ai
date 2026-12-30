# Demo guide

How to prepare and show the demo. Run every command from the project folder. To install and start the project for the first time, see the [README](../README.md).

## 1. Prepare, on the day of the demo

Make fresh data each time: the unusual use is shown for 24 hours only.

**This deletes all local data of this project**, the database and the simulator's meters:

```bash
docker compose down --volumes
docker compose up -d --build
```

Wait until this replies `{"status":"ok","database":"reachable"}`:

```bash
curl http://localhost:8000/health
```

Then make the demo account:

```bash
docker compose exec -T backend python /scripts/seed_demo.py > demo-output.txt
cat demo-output.txt
```

`demo-output.txt` holds the only copy of the device keys. Git ignores it: do not share it.

## 2. Start the sensors

In a second terminal, and leave it open. It sends a reading for each device every 15 minutes, until you press Ctrl+C:

```bash
$(tail -1 demo-output.txt)
```

## 3. Log in

1. Open <http://localhost:8000/docs>.
2. Open `POST /api/v1/auth/login`, press **Try it out**, and send:

   ```json
   {"email": "demo@example.com", "password": "demo-password"}
   ```

3. Copy the `access_token` from the reply, press **Authorize** at the top, and paste it. It lasts 24 hours.

## 4. What to show

`GET /api/v1/sites` gives the site's id. It is 1 after a fresh start.

- `/sites/1/dashboard`: 120 EGP left, for about 2.6 days
- `/sites/1/usage/breakdown`: the AC in Room 1 uses the most
- `/sites/1/room-costs`: what each room should pay, from the tariff
- `/sites/1/forecast`: the next day, 7 days and 30 days
- `/sites/1/anomalies`: one hour in which the AC used about 3 times its usual
- `/sites/1/recommendations`: recharge soon, and use the AC less
- `/notifications`: the alert about that hour

## 5. Show a low balance alert

Start this about 15 minutes before you want to show it. The balance must fall below 50 EGP, which takes up to 7 minutes, and the backend reads the meter only at :00, :15, :30 and :45.

```bash
METER=$(grep -o 'DEMO-[0-9-]*' demo-output.txt)
curl -X PATCH http://localhost:8001/meters/$METER -H "Content-Type: application/json" -d '{"daily_spend_egp": 20000}'
```

After the next quarter hour, `/notifications` has `low_balance` and `running_out_soon`.

Then go back to normal spending, and recharge:

```bash
curl -X PATCH http://localhost:8001/meters/$METER -H "Content-Type: application/json" -d '{"daily_spend_egp": 45}'
curl -X POST http://localhost:8001/meters/$METER/recharge -H "Content-Type: application/json" -d '{"amount_egp": 300}'
```

The dashboard shows the new balance after the next quarter hour. Each of these alerts comes again only after a recharge.

## 6. Stop

Press Ctrl+C in the sensors' terminal, then stop the app. This keeps the data:

```bash
docker compose down
```

## Good to know

- The prices in `backend/app/tariff.json` are made up until someone puts in the official ones. Say so if you show the room costs.
- The sensors and the meter are separate, so the kWh and the EGP do not match exactly.
- The demo password is public. Never run the demo on a server that is online.
