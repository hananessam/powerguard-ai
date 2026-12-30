# 02. Login, sites and devices

**Purpose:** a person signs in and describes their place: site, spaces, meter and devices.

## Rules

- Passwords have at least 8 characters and are stored as an Argon2 hash.
- Login returns a JWT that lasts 24 hours. The app sends it as `Authorization: Bearer <token>`.
- A wrong email and a wrong password give the same `401` message.
- People see only their own sites. Anything else returns `404`, as if it did not exist.
- Each device gets its own secret key. It is shown **once**; only its SHA-256 hash is stored.
- A sensor measures one separate load. Do not measure a room's circuit and also an AC on that circuit, or the use is counted twice.

## Endpoints

- `POST /auth/register`, `POST /auth/login`, `GET /me`
- `GET, POST /sites` and `GET, PATCH, DELETE /sites/{id}`
- `GET, POST /sites/{id}/spaces` and `PATCH, DELETE /spaces/{id}`
- `GET, POST /sites/{id}/devices` and `PATCH, DELETE /devices/{id}`
- `POST /devices/{id}/new-key`: the old key stops working
- `GET, POST, PATCH, DELETE /sites/{id}/meter`

Register:

```json
{"name": "Sara", "email": "sara@example.com", "password": "at-least-8"}
```

Login reply:

```json
{"access_token": "...", "token_type": "bearer"}
```

Add a space:

```json
{"name": "Room 1", "kind": "room", "parent_id": 2}
```

Add a device, then its reply:

```json
{"name": "Bedroom AC", "type": "ac", "space_id": 3}
```
```json
{"id": 7, "name": "Bedroom AC", "type": "ac", "space_id": 3, "is_active": true, "device_key": "shown-once"}
```

Connect a meter:

```json
{"external_id": "SIM-001", "low_balance_egp": 50}
```

## Behaviour to know

- Deleting a device only switches it off, so old readings still count. Its key stops working.
- A room is the lowest level: it cannot contain other spaces (`409`). A space that contains others cannot become a room.
- A space that has child spaces or any device, even one switched off, cannot be deleted: `409`.
- A meter's `external_id` cannot be edited. Delete the meter and add the new one; its history goes too.
- An email or meter that is already used gives `409`.
- Version 1 cannot prove that a person owns a meter. That needs the electricity company.

## Done when

- Register, login and the full setup of a floor with two rooms work from the `/docs` page.
- A second user gets `404` on every site, space, device and meter of the first.
- The device key appears in the create and new-key replies and nowhere else.
