# NetPulse

A FastAPI application for registering network devices, updating their status
and recording offline alerts. It uses in-memory storage, not a database.

## Run

Open the NetPulse folder in VS Code and run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Select `.venv/bin/python` using **Python: Select Interpreter** in VS Code.
Open http://127.0.0.1:8000/docs to use Swagger.

Device and alert data are cleared when the server restarts. Run one worker.

## Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/devices` | Register a device (201; 409 for duplicate ID) |
| GET | `/devices` | List devices |
| GET | `/devices/{device_id}` | Get a device (404 if missing) |
| PATCH | `/devices/{device_id}/status` | Update status (404 if missing) |
| GET | `/alerts` | List alerts |
| GET | `/health` | Return `{"status":"ok"}` |

Invalid input returns 422. Device types are `router`, `switch` and `server`.
Status is `online` or `offline`, defaulting to `online`. IP addresses must be IPv4.

FastAPI generates `/openapi.json` from the routes and Pydantic models.
Swagger uses it to display the API documentation and request examples.

## Try it in Swagger

1. Register a device using **POST /devices**:

   ```json
   {
     "device_id": "RTR-101",
     "name": "Branch Router",
     "device_type": "router",
     "ip_address": "192.168.10.1",
     "status": "online"
   }
   ```

2. Use **PATCH /devices/{device_id}/status** with `RTR-101` and this body twice:

   ```json
   {"status": "offline"}
   ```

3. Use **GET /alerts**. There is exactly one alert.

Registering an offline device creates no alert. Another online-to-offline
transition after recovery creates a new alert.

## Screenshots

### Six Swagger endpoints

![Six Swagger endpoints](docs/images/01-swagger-endpoints.png)

### Successful registration - HTTP 201

![Successful registration](docs/images/02-registration.png)

### One alert after two offline updates

![One offline alert](docs/images/03-offline-alert.png)

### Test results

Run from the project root:

```bash
source .venv/bin/activate
python -m pytest -q
```

![Pytest terminal output](docs/images/04-pytest.png)

19 tests passed, with one dependency deprecation warning.
Each test uses fresh in-memory storage.

## Architecture

- **Routes:** Accept HTTP requests and translate errors into 404 or 409 responses.
- **Service:** Applies registration rules and detects online-to-offline transitions.
- **Repository:** Stores devices and alerts in a dictionary and list, returning copies.
- **Event:** Creates the offline alert message and UTC timestamp, then saves it
  through the repository.
- **Models:** Validate request fields and define response data.

NetPulse is a modular monolith: all layers run together as one FastAPI application.
A database repository can later replace the in-memory repository by keeping the
same methods and updating the service's repository type, without changing its
business rules.
