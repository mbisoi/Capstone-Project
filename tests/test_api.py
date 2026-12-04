import pytest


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
        ("get", "/devices/summary"),
        ("get", "/devices/{device_id}"),
        ("get", "/devices/{device_id}/probe"),
        ("patch", "/devices/{device_id}/status"),
        ("get", "/alerts"),
        ("get", "/analytics/devices"),
        ("get", "/health"),
        ("post", "/auth/login"),
        ("get", "/auth/me"),
    }
    assert "409" in schema["paths"]["/devices"]["post"]["responses"]
    for path, method in [
        ("/devices/{device_id}", "get"),
        ("/devices/{device_id}/status", "patch"),
        ("/devices/{device_id}/probe", "get"),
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
    duplicate = client.post("/devices", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json() == {
        "detail": "Device 'RTR-101' already exists."
    }


def test_list_devices_filters_searches_and_paginates(client):
    devices = [
        {
            "device_id": "SW-001",
            "name": "Cisco Access Switch",
            "device_type": "switch",
            "ip_address": "192.168.10.4",
            "status": "online",
        },
        {
            "device_id": "RTR-002",
            "name": "Cisco Branch Router",
            "device_type": "router",
            "ip_address": "192.168.10.2",
            "status": "online",
        },
        {
            "device_id": "SRV-001",
            "name": "Database Server",
            "device_type": "server",
            "ip_address": "192.168.10.3",
            "status": "offline",
        },
        {
            "device_id": "RTR-001",
            "name": "Office Router",
            "device_type": "router",
            "ip_address": "192.168.10.1",
            "status": "offline",
        },
    ]
    for device in devices:
        assert client.post("/devices", json=device).status_code == 201

    all_devices = client.get("/devices").json()
    assert [device["device_id"] for device in all_devices] == [
        "RTR-001",
        "RTR-002",
        "SRV-001",
        "SW-001",
    ]
    assert [
        device["device_id"]
        for device in client.get("/devices?status=offline").json()
    ] == ["RTR-001", "SRV-001"]
    assert [
        device["device_id"]
        for device in client.get("/devices?device_type=router").json()
    ] == ["RTR-001", "RTR-002"]
    assert [
        device["device_id"]
        for device in client.get("/devices?search=CISCO").json()
    ] == ["RTR-002", "SW-001"]
    assert [
        device["device_id"]
        for device in client.get("/devices?limit=2&offset=1").json()
    ] == ["RTR-002", "SRV-001"]


def test_list_devices_combines_filters_and_returns_empty_matches(client):
    devices = [
        {
            "device_id": "RTR-CHENNAI-01",
            "name": "Chennai Edge Router",
            "device_type": "router",
            "ip_address": "192.168.80.10",
            "status": "online",
        },
        {
            "device_id": "RTR-CHENNAI-02",
            "name": "Chennai Backup Router",
            "device_type": "router",
            "ip_address": "192.168.80.11",
            "status": "offline",
        },
        {
            "device_id": "SW-CHENNAI-01",
            "name": "Chennai Floor Switch",
            "device_type": "switch",
            "ip_address": "10.20.80.21",
            "status": "online",
        },
    ]
    for device in devices:
        assert client.post("/devices", json=device).status_code == 201

    filtered = client.get(
        "/devices?search=Chennai&status=online&device_type=router"
    )
    assert filtered.status_code == 200
    assert [device["device_id"] for device in filtered.json()] == [
        "RTR-CHENNAI-01"
    ]
    assert client.get("/devices?search=NoSuchDevice").json() == []


def test_offset_without_limit_uses_default_page_size(client):
    for index in range(1, 22):
        response = client.post(
            "/devices",
            json={
                "device_id": f"DEV-{index:02}",
                "name": f"Device {index}",
                "device_type": "server",
                "ip_address": f"10.0.0.{index}",
            },
        )
        assert response.status_code == 201

    response = client.get("/devices?offset=20")
    assert response.status_code == 200
    assert [device["device_id"] for device in response.json()] == ["DEV-21"]


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1"])
def test_invalid_list_pagination_returns_422(client, query):
    assert client.get(f"/devices?{query}").status_code == 422


def test_missing_device_returns_404(client):
    response = client.get("/devices/missing")
    assert response.status_code == 404
    assert response.json()["detail"] == "Device 'missing' was not found."
    response = client.patch("/devices/missing/status", json={"status": "offline"})
    assert response.status_code == 404
    assert response.json()["detail"] == "Device 'missing' was not found."


def test_device_summary_endpoint(client, payload):
    assert client.get("/devices/summary").json() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }
    client.post("/devices", json=payload)
    client.post(
        "/devices",
        json={
            "device_id": "SW-102",
            "name": "Floor Switch",
            "device_type": "switch",
            "ip_address": "192.168.10.2",
        },
    )
    client.post(
        "/devices",
        json={
            "device_id": "RTR-103",
            "name": "Backup Router",
            "device_type": "router",
            "ip_address": "192.168.10.3",
        },
    )
    assert client.get("/devices/summary").json() == {
        "total_devices": 3,
        "online_count": 3,
        "offline_count": 0,
        "device_types": ["router", "switch"],
    }
    client.patch("/devices/RTR-101/status", json={"status": "offline"})
    assert client.get("/devices/summary").json() == {
        "total_devices": 3,
        "online_count": 2,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_probe_endpoint_does_not_change_device_or_alerts(client, payload):
    client.post("/devices", json=payload)
    response = client.get("/devices/RTR-101/probe")
    assert response.status_code == 200
    assert response.json() == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }
    assert client.get("/devices/RTR-101").json()["status"] == "online"
    assert client.get("/alerts").json() == []
    assert client.get("/devices/missing/probe").status_code == 404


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
