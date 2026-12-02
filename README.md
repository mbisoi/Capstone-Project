# NetPulse

A small FastAPI network-monitoring learning project. It uses in-memory storage
and simulated probes: it does not contact real devices or use a database.

## Run the project

From the NetPulse project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs to use Swagger. Select `.venv/bin/python` as
the VS Code interpreter. Device and alert data are cleared when the server
restarts; use one server process.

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

## Tests

Run the automated tests from the project folder:

```bash
python -m pytest -q
```

The tests use fresh in-memory repositories. They cover registration, errors,
status transitions, summaries, probe results and API behavior. The current
suite passes **24 tests**.

## Architecture

- **Routes:** Handle HTTP requests and return API responses.
- **Service:** Enforces device rules, calculates summaries and detects status
  transitions without depending on HTTP.
- **Repository:** Stores device and alert data in memory and returns copies.
  Its protocol describes the methods a replacement repository must provide.
- **Events:** Record an alert after an online-to-offline transition.
- **Probe:** Demonstrates asynchronous waiting without real network access.

These modules run together as one modular monolith. The repository can later
be replaced with another implementation while keeping the service rules.
