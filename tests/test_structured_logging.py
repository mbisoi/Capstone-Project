import json
import re

import structlog
from fastapi.testclient import TestClient

from app.db.database import get_session
from app.db.models import UserRow
from app.dependencies import get_device_service
from app.logging_config import configure_logging
from app.main import app
from app.security import create_access_token


def parse_json_events(records) -> list[dict[str, object]]:
    events = []
    for record in records:
        if not record.name.startswith("netpulse"):
            continue
        try:
            events.append(json.loads(record.getMessage()))
        except json.JSONDecodeError:
            continue
    return events


def test_request_ids_are_generated_accepted_and_replaced_when_invalid(client):
    generated = client.get("/health")
    generated_id = generated.headers["X-Request-ID"]
    assert re.fullmatch(r"[a-f0-9]{32}", generated_id)

    supplied = client.get(
        "/health", headers={"X-Request-ID": "lab-trace-301"}
    )
    assert supplied.headers["X-Request-ID"] == "lab-trace-301"

    invalid = client.get(
        "/health", headers={"X-Request-ID": "not a safe request id"}
    )
    invalid_id = invalid.headers["X-Request-ID"]
    assert invalid_id != "not a safe request id"
    assert re.fullmatch(r"[a-f0-9]{32}", invalid_id)


def test_transition_events_share_request_id_and_do_not_log_body(client, caplog):
    registration_id = "lab-register-401"
    response = client.post(
        "/devices",
        headers={"X-Request-ID": registration_id},
        json={
            "device_id": "RTR-LOG-401",
            "name": "Log Test Router",
            "device_type": "router",
            "ip_address": "192.168.10.41",
        },
    )
    assert response.status_code == 201
    assert response.headers["X-Request-ID"] == registration_id
    registration_events = parse_json_events(caplog.records)
    registration_names = {
        event.get("event")
        for event in registration_events
        if event.get("request_id") == registration_id
    }
    assert "device_registration_requested" in registration_names
    assert "device_registered" in registration_names
    caplog.clear()

    request_id = "lab-trace-401"
    response = client.patch(
        "/devices/RTR-LOG-401/status",
        headers={"X-Request-ID": request_id},
        json={"status": "offline", "private_marker": "DO-NOT-LOG"},
    )
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == request_id

    events = parse_json_events(caplog.records)
    output = "\n".join(record.getMessage() for record in caplog.records)
    correlated = [event for event in events if event.get("request_id") == request_id]
    by_name = {event.get("event"): event for event in correlated}
    for name in (
        "device_status_changed",
        "offline_alert_created",
        "request_completed",
    ):
        assert name in by_name
    assert by_name["device_status_changed"]["level"] == "info"
    assert by_name["device_status_changed"]["device_id"] == "RTR-LOG-401"
    assert by_name["offline_alert_created"]["device_id"] == "RTR-LOG-401"
    assert by_name["request_completed"]["status_code"] == 200
    assert by_name["request_completed"]["path"] == "/devices/{device_id}/status"
    assert "timestamp" in by_name["request_completed"]
    assert "duration_ms" in by_name["request_completed"]
    assert "DO-NOT-LOG" not in output

    caplog.clear()
    repeated = client.patch(
        "/devices/RTR-LOG-401/status",
        headers={"X-Request-ID": request_id},
        json={"status": "offline"},
    )
    assert repeated.status_code == 200
    repeated_events = parse_json_events(caplog.records)
    assert not any(
        event.get("event") == "offline_alert_created"
        for event in repeated_events
    )
    assert len(client.get("/alerts").json()) == 1


def test_domain_warning_and_completion_are_safe(client, caplog):
    response = client.get(
        "/devices/unknown-404?token=query-secret",
        headers={"X-Request-ID": "lab-trace-301"},
    )
    assert response.status_code == 404
    assert response.headers["X-Request-ID"] == "lab-trace-301"

    events = parse_json_events(caplog.records)
    output = "\n".join(record.getMessage() for record in caplog.records)
    warnings = [
        event
        for event in events
        if event.get("event") == "device_not_found"
    ]
    assert len(warnings) == 1
    assert warnings[0]["level"] == "warning"
    assert warnings[0]["error_type"] == "DeviceNotFoundError"
    assert warnings[0]["device_id"] == "unknown-404"
    completed = next(
        event for event in events if event.get("event") == "request_completed"
    )
    assert completed["request_id"] == "lab-trace-301"
    assert completed["status_code"] == 404
    assert completed["path"] == "/devices/{device_id}"
    app_output = "\n".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("netpulse")
    )
    assert "query-secret" not in app_output


def test_duplicate_device_logs_one_safe_conflict_warning(client, caplog):
    payload = {
        "device_id": "RTR-DUP-401",
        "name": "Duplicate Test Router",
        "device_type": "router",
        "ip_address": "192.168.10.42",
    }
    assert client.post("/devices", json=payload).status_code == 201
    caplog.clear()

    response = client.post(
        "/devices",
        headers={"X-Request-ID": "lab-trace-409"},
        json=payload,
    )
    assert response.status_code == 409
    assert response.json() == {
        "detail": "Device 'RTR-DUP-401' already exists."
    }
    assert response.headers["X-Request-ID"] == "lab-trace-409"

    events = parse_json_events(caplog.records)
    warnings = [
        event
        for event in events
        if event.get("event") == "device_already_exists"
    ]
    assert len(warnings) == 1
    assert warnings[0]["level"] == "warning"
    assert warnings[0]["error_type"] == "DeviceAlreadyExistsError"
    assert warnings[0]["device_id"] == "RTR-DUP-401"
    assert any(
        event.get("event") == "request_completed"
        and event.get("request_id") == "lab-trace-409"
        and event.get("status_code") == 409
        for event in events
    )


def test_redaction_masks_fake_token_in_json_output(client, caplog):
    configure_logging()
    configure_logging()
    caplog.clear()
    structlog.get_logger("netpulse.redaction_test").info(
        "redaction_demo",
        ToKeN="DEMO-DO-NOT-USE",
        device_id="RTR-TEST",
    )

    records = caplog.records
    event = next(
        event
        for event in parse_json_events(records)
        if event.get("event") == "redaction_demo"
    )
    output = "\n".join(record.getMessage() for record in records)
    assert event["ToKeN"] == "***"
    assert event["device_id"] == "RTR-TEST"
    assert "DEMO-DO-NOT-USE" not in output


def test_unexpected_error_is_logged_without_exception_message(
    isolated_session_factory, caplog
):
    with isolated_session_factory.begin() as session:
        user = UserRow(username="test-admin", hashed_password="unused", role="admin")
        session.add(user)
        session.flush()
        token = create_access_token(user.id)

    def override_get_session():
        session = isolated_session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def fail_service():
        raise RuntimeError("database password must not appear")

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_device_service] = fail_service
    caplog.clear()
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.get(
                "/devices",
                headers={"X-Request-ID": "lab-trace-error", "Authorization": f"Bearer {token}"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "lab-trace-error"
    records = caplog.records
    output = "\n".join(record.getMessage() for record in records)
    events = parse_json_events(records)
    failure = next(
        event for event in events if event.get("event") == "request_failed"
    )
    assert failure["level"] == "error"
    assert failure["exception_type"] == "RuntimeError"
    assert failure["stack_trace"]
    completed = next(
        event for event in events if event.get("event") == "request_completed"
    )
    assert completed["status_code"] == 500
    assert "database password must not appear" not in output
