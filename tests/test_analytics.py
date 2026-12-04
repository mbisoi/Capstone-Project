from datetime import datetime, timezone

from app.db.models import AlertRow


def test_analytics_empty_database(client):
    response = client.get(
        "/analytics/devices", headers={"X-Request-ID": "analytics-empty"}
    )
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "analytics-empty"
    assert response.json() == {
        "total_devices": 0,
        "online_devices": 0,
        "offline_devices": 0,
        "devices_by_type": [],
        "total_alerts": 0,
        "alerts_per_device": [],
        "repeated_alert_devices": [],
        "latest_alerts": [],
    }


def test_analytics_joins_grouped_counts_and_latest_alerts(
    client, isolated_session_factory
):
    for device in [
        {
            "device_id": "RTR-01",
            "name": "Primary Router",
            "device_type": "router",
            "ip_address": "192.168.10.1",
            "status": "online",
        },
        {
            "device_id": "RTR-02",
            "name": "Backup Router",
            "device_type": "router",
            "ip_address": "192.168.10.2",
            "status": "offline",
        },
        {
            "device_id": "SW-01",
            "name": "Switch",
            "device_type": "switch",
            "ip_address": "192.168.10.3",
            "status": "online",
        },
        {
            "device_id": "SRV-01",
            "name": "Server",
            "device_type": "server",
            "ip_address": "192.168.10.4",
            "status": "offline",
        },
    ]:
        assert client.post("/devices", json=device).status_code == 201

    with isolated_session_factory.begin() as session:
        session.add_all(
            [
                AlertRow(
                    device_id="RTR-01",
                    message="Old router alert",
                    timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
                ),
                AlertRow(
                    device_id="RTR-01",
                    message="First at latest timestamp",
                    timestamp=datetime(2024, 1, 3, tzinfo=timezone.utc),
                ),
                AlertRow(
                    device_id="RTR-01",
                    message="Latest router alert",
                    timestamp=datetime(2024, 1, 3, tzinfo=timezone.utc),
                ),
                AlertRow(
                    device_id="SW-01",
                    message="Switch alert",
                    timestamp=datetime(2024, 1, 2, tzinfo=timezone.utc),
                ),
                AlertRow(
                    device_id="RTR-01",
                    message="Inserted later but older",
                    timestamp=datetime(2024, 1, 2, tzinfo=timezone.utc),
                ),
            ]
        )

    devices_before = client.get("/devices").json()
    alerts_before = client.get("/alerts").json()
    response = client.get("/analytics/devices")
    assert response.status_code == 200
    data = response.json()

    assert (data["total_devices"], data["online_devices"], data["offline_devices"]) == (
        4, 2, 2
    )
    assert data["devices_by_type"] == [
        {"device_type": "router", "total": 2, "online": 1, "offline": 1},
        {"device_type": "server", "total": 1, "online": 0, "offline": 1},
        {"device_type": "switch", "total": 1, "online": 1, "offline": 0},
    ]
    assert data["total_alerts"] == 5
    assert data["alerts_per_device"] == [
        {"device_id": "RTR-01", "name": "Primary Router", "alert_count": 4},
        {"device_id": "RTR-02", "name": "Backup Router", "alert_count": 0},
        {"device_id": "SRV-01", "name": "Server", "alert_count": 0},
        {"device_id": "SW-01", "name": "Switch", "alert_count": 1},
    ]
    assert data["repeated_alert_devices"] == [
        {"device_id": "RTR-01", "name": "Primary Router", "alert_count": 4}
    ]
    assert data["latest_alerts"] == [
        {
            "id": 3,
            "device_id": "RTR-01",
            "name": "Primary Router",
            "message": "Latest router alert",
            "timestamp": "2024-01-03T00:00:00Z",
        },
        {
            "id": 4,
            "device_id": "SW-01",
            "name": "Switch",
            "message": "Switch alert",
            "timestamp": "2024-01-02T00:00:00Z",
        },
    ]
    assert client.get("/devices").json() == devices_before
    assert client.get("/alerts").json() == alerts_before


def test_analytics_devices_without_alerts(client):
    assert client.post(
        "/devices",
        json={
            "device_id": "RTR-01",
            "name": "Router",
            "device_type": "router",
            "ip_address": "192.168.10.1",
        },
    ).status_code == 201
    data = client.get("/analytics/devices").json()
    assert data["total_alerts"] == 0
    assert data["alerts_per_device"] == [
        {"device_id": "RTR-01", "name": "Router", "alert_count": 0}
    ]
    assert data["repeated_alert_devices"] == []
    assert data["latest_alerts"] == []
