# NetPulse

A small FastAPI network-monitoring learning project. Hands-on 3 adds local
SQLite persistence; probes remain simulated and do not contact real devices.

## Run the project

From the NetPulse project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8001
```

Open http://127.0.0.1:8001/docs to use Swagger. Select `.venv/bin/python` as
the VS Code interpreter. Device and alert data persist in `netpulse.db` across
server restarts. The database file is local and ignored by Git; use one server
process.

## Hands-on 1 — Network monitoring API

Completed the original device-monitoring API with these six endpoints:

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/devices` | Register a router, switch or server (201) |
| GET | `/devices` | List registered devices |
| GET | `/devices/{device_id}` | Get a device (404 if missing) |
| PATCH | `/devices/{device_id}/status` | Change a device's status |
| GET | `/alerts` | List offline-transition alerts |
| GET | `/health` | Check application health |

Device IDs must be unique (409 if already registered). Device types are
`router`, `switch` or `server`; status is `online` or `offline`; IP addresses
must be valid IPv4 addresses. Invalid input returns 422.

The service records an alert only when a stored device changes from `online`
to `offline`. Registering a device as offline or repeating an offline update
does not create another alert.

## Hands-on 2 — Python backend fundamentals

Extended the same application without removing the Hands-on 1 endpoints:

- Added a `DeviceRepository` protocol for the existing in-memory repository.
- Added **GET `/devices/summary`** for total devices, online/offline counts and
  sorted unique device types.
- Centralized duplicate-device (409) and missing-device (404) responses in
  FastAPI exception handlers. Validation errors still return 422.
- Added **GET `/devices/{device_id}/probe`**, a simulated asynchronous check.
  It does not contact a device, change its status or create alerts.
- Added `python -m examples.async_probe_demo` to compare three sequential
  simulated waits with three concurrent waits. On this machine, the runs took
  about 0.60 and 0.20 seconds respectively.

There are now eight API endpoints in total.

## Hands-on 3 — Database integration and Python runtime

Replaced the in-memory repository in application wiring with a SQLAlchemy
repository that implements the existing `DeviceRepository` protocol. The
`DeviceService`, routes, response models and eight endpoints retain their
existing contracts.

- SQLite stores devices and alerts in the local `netpulse.db` file. Tables are
  created when the application starts; no database server or migrations are
  required.
- A request-scoped SQLAlchemy session is shared through the service and
  repository for each request. It commits once on success, rolls back on an
  exception, and always closes. Neither routes nor the service commit.
- An online-to-offline status update and its alert are staged in the same
  transaction, so both persist together or neither does.
- The test suite uses a fresh temporary SQLite database, not the app's local
  database. It covers persistence across sessions and rollback behavior.
- `python -m examples.sqlite_crud_demo` demonstrates create, read, update and
  delete against a disposable database. NetPulse has no public DELETE endpoint.

### ASGI and WSGI

Uvicorn is the ASGI server and FastAPI is the ASGI application it runs. ASGI
supports asynchronous endpoints such as the simulated probe. Database lookups
use synchronous route handlers or a synchronous dependency, keeping synchronous
SQLAlchemy calls outside the async event loop. This differs from the older
WSGI interface, which is synchronous.

## Hands-on 4 — Structured logging and request tracing

Application events are emitted as one JSON record each. The request middleware
accepts a safe `X-Request-ID` value (1–64 letters, numbers, underscores or
hyphens), or generates one, then returns it in the response header. The same
ID is included in application events for that request.

Example fields:

```json
{
  "event": "device_status_changed",
  "level": "info",
  "timestamp": "2026-12-04T03:55:36.602012Z",
  "request_id": "lab-trace-401",
  "device_id": "RTR-LOG-401",
  "previous_status": "online",
  "status": "offline"
}
```

- **INFO:** registration requests/results, status changes, created alerts and
  completed requests with route, status code and duration.
- **WARNING:** handled missing-device (404) and duplicate-device (409) errors.
- **ERROR:** unexpected failures with exception type and stack frames; the
  exception message is omitted from the structured event.
- Exact sensitive keys `password`, `token`, `api_key`, `authorization` and
  `secret` are masked case-insensitively as a last-resort safety net.

`request_id` identifies one HTTP request; `device_id` identifies the device
involved. Do not log request bodies, credentials, personal data or nested
sensitive data. The redaction processor only masks configured top-level keys.
The synchronous SQLAlchemy operations continue to run in synchronous FastAPI
routes/dependencies, rather than blocking the async probe's event loop.

## Tests

Run the automated tests from the project folder:

```bash
python -m pytest -q
```

The tests use fresh in-memory repositories for service-rule unit tests and
temporary SQLite files for API/database tests. They cover registration,
errors, status transitions, summaries, probes, persistence and rollback.
They also check request-ID handling, correlated JSON events, handled errors,
and redaction, plus isolated user-model and schema checks.

## Hands-on 5 — Searchable inventory and demo data

`GET /devices` keeps its JSON list response and supports optional `status`,
`device_type`, case-insensitive `search`, `limit` (1–100) and `offset`
parameters. Results are sorted by device ID before pagination. Requests with
only an offset use a default page size of 20; without pagination parameters,
all matching devices are returned.

Run `python scripts/seed_devices.py` from the project root to add the 15
Hands-on 5 demo devices to the existing SQLite database. The script uses the
application's SQLAlchemy session and service, gives demo records stable IDs,
skips matching names/IP addresses on reruns, and reports inserted/skipped
counts. It does not update or remove existing records. Run it twice to verify
idempotency.

The React and TypeScript dashboard in `frontend/` fetches `GET /devices`,
calculates total/online/offline counts, and displays the returned inventory.
It includes loading, error and empty states and uses Vite's development proxy
to reach the API at `http://127.0.0.1:8001`; it contains no sample device data.
Start the API from the project root, then use a second terminal:

```bash
cd frontend
npm install
npm run build
npm run dev
```

## Hands-on 6 — Device registration and API-backed filters

The React dashboard's **Add device** form posts the device ID, name, type and
IPv4 address to `POST /devices`; the API applies its normal validation and
registers new devices as online. Duplicate IDs and invalid requests show the
API error, and a successful registration refreshes the counts and inventory.
Search, status and device-type controls send their selected filters to
`GET /devices`. Summary cards always reflect the full inventory, even when
the table is filtered. Clear filters restores the complete list. This level
does not add pagination controls or status editing.

## Hands-on 7 — SQLite device and alert analytics

`GET /analytics/devices` is a read-only analytics endpoint. It returns device
totals, online/offline counts grouped by device type, the total number of
alert rows, alert counts for every device (including zero), devices with more
than one alert, and the latest alert for each device that has alerts. Latest
alerts are ordered by timestamp descending; ties use the larger alert ID.
Timestamps are returned in UTC. Empty databases return zero counts and empty
lists. The total counts all alert rows; the per-device lists join alerts to
registered devices.

The SQLAlchemy queries use `COUNT` and `GROUP BY`, a left outer join for
zero-alert devices, an inner join with `HAVING` for repeated alerts, and a
correlated latest-alert subquery using `AND`/`OR`. Inspect plans against the
local database with SQLite's `EXPLAIN QUERY PLAN` when investigating
performance. On the small lab database, SQLite scans devices and alerts,
uses the device primary-key index and creates temporary grouping/sorting
structures; it also scans alerts in the correlated latest-alert subquery.
No new index is added without a representative workload: an index on
`alerts(device_id, timestamp, id)` may be useful for larger alert histories
and should be measured before introducing a schema migration.

The dashboard's device analytics bars and alert analytics use
`GET /analytics/devices` via the Vite proxy. Repeated-alert counts come from
the returned device list, and latest cards show the latest alert per device.
Analytics reload after a successful registration and have independent
loading, empty, error and retry states. Inventory filters do not alter the
overall analytics.

### Demo alerts

Back up the existing database before seeding or cleanup. For example, from
the project root, this creates a SQLite snapshot outside the repository and
refuses to overwrite an existing backup:

```bash
python -c "import sqlite3; from pathlib import Path; p=Path('../NetPulse-backups/netpulse-before-alerts.db'); p.parent.mkdir(parents=True, exist_ok=True); p.open('xb').close(); src=sqlite3.connect('file:netpulse.db?mode=ro', uri=True); dst=sqlite3.connect(p); src.backup(dst); print('Backup integrity:', dst.execute('PRAGMA integrity_check').fetchone()[0]); dst.close(); src.close()"
```

After confirming the backup is valid, run:

```bash
python scripts/seed_demo_alerts.py
python scripts/seed_demo_alerts.py
```

The script adds four uniquely marked alerts to the existing Hands-on 5
Cisco core router, branch switch and backup server. It identifies devices by
name and IP, requires exactly one match for each, and stops on a conflicting
marker. Two alerts belong to the router; no device status is changed.
Repeated runs skip the same alert markers. IDs and inserted/skipped counts
are printed. Records are demonstrative, not real offline transitions.

To remove only these exact marked alerts from their matching devices, run
`python scripts/seed_demo_alerts.py --cleanup`. Cleanup does not alter device
rows or other alerts; it also requires the three matching devices to exist.
Backups and the local database should not be committed or included in a
source archive.

## Hands-on 8 — Authentication and secure coding

The assessment and remaining limitations are in
[SECURITY_ASSESSMENT.md](SECURITY_ASSESSMENT.md). Back up `netpulse.db` before
schema changes. Startup adds the `users` table without replacing device or alert
tables. SQLite user creation times are recorded as UTC and responses include
the UTC timezone.

Passwords are stored as Argon2 hashes, not plaintext. A password hash verifies
credentials; an HS256 signature instead protects the integrity of a 30-minute
access token. At startup a random local `JWT_SECRET_KEY` is created in the
ignored `.env` file if none is configured. Keep it private and stable: changing
it invalidates existing tokens. For deployment, use managed secrets and HTTPS;
do not use `.env.example` placeholders as actual credentials.

Before creating demo accounts, edit the existing local `.env` file and add
`DEMO_ADMIN_PASSWORD` and `DEMO_VIEWER_PASSWORD`, each at least 12 characters
and not a placeholder. Choose distinct passwords locally; never share them in
chat, commit them, or capture them in screenshots. Leave the existing signing
key unchanged. Then run from the project root:

```bash
python -m scripts.seed_users
python -m scripts.seed_users
```

The accounts are named `admin` and `viewer`. The first run inserts missing
accounts; subsequent runs skip existing usernames without changing passwords,
roles or other records. Editing `.env` later does not change existing account
passwords. The API and frontend must both be started before signing in.

| Operation | Unauthenticated | Viewer | Admin |
| --- | --- | --- | --- |
| Health, login, local docs | Public | Public | Public |
| Devices, alerts, analytics and simulated probe | 401 | Read | Read |
| Register device, change status | 401 | 403 | Allowed |
| `/auth/me` | 401 | Own profile | Own profile |

Use the **Authorize** button in Swagger with a token from `/auth/login`, or
sign in on the React dashboard at http://127.0.0.1:5173. The dashboard hides
write controls for viewers, but the API enforces the permissions. The React
token and profile exist only in memory: logout clears the dashboard and refresh
requires signing in again. A 401 returns to login; a 403 reports a permission
error. The probe remains simulated and read-only.

For verification, run `python -m pytest -q`, `git diff --check`, and in
`frontend/`, `npm run build`. Tests use isolated databases. Browser checks of
both roles and screenshots must never show passwords, hashes or tokens.
This lab uses local HTTP and does not provide MFA, refresh tokens, token
revocation, password reset or production rate limiting.

The local demo screenshots and verification output are in
[`docs/images/hands-on-8-authentication/`](docs/images/hands-on-8-authentication/).

## Architecture

- **Routes:** Handle HTTP requests and return API responses.
- **Service:** Enforces device rules, calculates summaries and detects status
  transitions without depending on HTTP.
- **Repository:** Implements the storage contract. Hands-on 1 and 2 used
  in-memory storage; Hands-on 3 uses SQLAlchemy and SQLite. The service rules
  do not depend on either implementation.
- **Events:** Record an alert after an online-to-offline transition.
- **Probe:** Demonstrates asynchronous waiting without real network access.

These modules run together as one modular monolith. The repository can later
be replaced with another implementation while keeping the service rules.
