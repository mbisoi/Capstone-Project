import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes import devices
from app.services.device_service import DeviceService


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(
        devices, "service", DeviceService(InMemoryDeviceRepository())
    )
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def payload():
    return {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "status": "online",
    }


def test_six_endpoints_and_contract(client):
    schema = client.get("/openapi.json").json()
    methods = {
        (method, path)
        for path, operations in schema["paths"].items()
        for method in operations
    }
    assert methods == {
        ("post", "/devices"),
        ("get", "/devices"),
        ("get", "/devices/{device_id}"),
        ("patch", "/devices/{device_id}/status"),
        ("get", "/alerts"),
        ("get", "/health"),
    }
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    for path, method in [
        ("/devices/{device_id}", "get"),
        ("/devices/{device_id}/status", "patch"),
    ]:
        assert "404" in schema["paths"][path][method]["responses"]
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200


def test_registration_and_two_offline_updates(client, payload):
    response = client.post("/devices", json=payload)
    assert response.status_code == 201
    assert response.json() == payload
    assert client.get("/devices").json() == [payload]
    assert client.get("/devices/RTR-101").json() == payload
    for _ in range(2):
        response = client.patch(
            "/devices/RTR-101/status", json={"status": "offline"}
        )
        assert response.status_code == 200
        assert response.json()["status"] == "offline"
        alerts = client.get("/alerts").json()
        assert len(alerts) == 1
        assert alerts[0]["device_id"] == "RTR-101"
        assert set(alerts[0]) == {"device_id", "message", "timestamp"}
    assert client.post("/devices", json=payload).status_code == 409


def test_missing_device_returns_404(client):
    assert client.get("/devices/missing").status_code == 404
    response = client.patch("/devices/missing/status", json={"status": "offline"})
    assert response.status_code == 404


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("ip_address", "999.1.1.1"),
        ("ip_address", "::1"),
        ("device_type", "firewall"),
        ("status", "unknown"),
    ],
)
def test_invalid_registration_returns_422(client, payload, field, value):
    payload[field] = value
    assert client.post("/devices", json=payload).status_code == 422
    assert client.get("/devices").json() == []


def test_invalid_status_update_returns_422(client, payload):
    client.post("/devices", json=payload)
    response = client.patch(
        "/devices/RTR-101/status", json={"status": "unreachable"}
    )
    assert response.status_code == 422
    assert client.get("/devices/RTR-101").json()["status"] == "online"
    assert client.get("/alerts").json() == []
