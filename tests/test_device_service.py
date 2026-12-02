import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest

from app.models import DeviceCreate, DeviceSummary
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)
from app.services.probe import simulate_device_probe


@pytest.fixture
def repository():
    return InMemoryDeviceRepository()


@pytest.fixture
def service(repository):
    return DeviceService(repository)


@pytest.fixture
def device():
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
    )


def test_registration(service, device):
    registered = service.register(device)
    assert registered.model_dump() == device.model_dump()
    assert registered.status == "online"
    assert service.get(device.device_id) == registered
    assert service.list() == [registered]


def test_empty_device_summary(service):
    assert service.get_device_summary() == DeviceSummary(
        total_devices=0,
        online_count=0,
        offline_count=0,
        device_types=[],
    )


def test_device_summary_counts_and_sorts_unique_types(service, device):
    service.register(device)
    service.register(
        DeviceCreate(
            device_id="SW-102",
            name="Floor Switch",
            device_type="switch",
            ip_address="192.168.10.2",
        )
    )
    service.register(
        DeviceCreate(
            device_id="RTR-103",
            name="Backup Router",
            device_type="router",
            ip_address="192.168.10.3",
        )
    )

    summary = service.get_device_summary()
    assert summary == DeviceSummary(
        total_devices=3,
        online_count=3,
        offline_count=0,
        device_types=["router", "switch"],
    )

    service.update_status("RTR-101", "offline")
    summary = service.get_device_summary()
    assert summary.total_devices == 3
    assert summary.online_count == 2
    assert summary.offline_count == 1
    assert summary.device_types == ["router", "switch"]


def test_duplicate_registration(service, device):
    service.register(device)
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)
    assert len(service.list()) == 1


@pytest.mark.parametrize("operation", ["get", "update"])
def test_missing_device(service, operation):
    with pytest.raises(DeviceNotFoundError):
        if operation == "get":
            service.get("missing")
        else:
            service.update_status("missing", "offline")
    assert service.list_alerts() == []


def test_initial_offline_registration_has_no_alert(service, device):
    device.status = "offline"
    service.register(device)
    assert service.list_alerts() == []


def test_online_to_offline_creates_one_alert(service, device):
    service.register(device)
    updated = service.update_status(device.device_id, "offline")
    alerts = service.list_alerts()
    assert updated.status == "offline"
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id
    assert "online to offline" in alerts[0].message
    assert alerts[0].timestamp.utcoffset() == timedelta(0)


def test_repeated_offline_still_has_one_alert(service, device):
    service.register(device)
    service.update_status(device.device_id, "offline")
    service.update_status(device.device_id, "offline")
    assert len(service.list_alerts()) == 1


def test_new_transition_after_recovery_creates_another_alert(service, device):
    service.register(device)
    service.update_status(device.device_id, "online")
    assert service.list_alerts() == []
    service.update_status(device.device_id, "offline")
    service.update_status(device.device_id, "online")
    service.update_status(device.device_id, "offline")
    assert len(service.list_alerts()) == 2


def test_returned_objects_cannot_mutate_storage(service, repository, device):
    registered = service.register(device)
    registered.name = "Changed response"
    device.name = "Changed input"
    service.get(device.device_id).status = "offline"
    listed = service.list()
    listed[0].name = "Changed list"
    listed.clear()
    assert service.get(device.device_id).name == "Branch Router"
    assert service.get(device.device_id).status == "online"
    service.update_status(device.device_id, "offline")
    alerts = service.list_alerts()
    alerts[0].message = "Changed alert"
    alerts.clear()
    assert "online to offline" in service.list_alerts()[0].message
    original = service.list_alerts()[0]
    repository.save_alert(original)
    original.message = "Changed after save"
    assert "online to offline" in repository.list_alerts()[-1].message


def test_fresh_repository_is_empty(service, device):
    service.register(device)
    service.update_status(device.device_id, "offline")
    fresh = DeviceService(InMemoryDeviceRepository())
    assert fresh.list() == []
    assert fresh.list_alerts() == []


def test_concurrent_offline_updates_create_one_alert(service, device):
    service.register(device)
    with ThreadPoolExecutor(max_workers=4) as executor:
        updates = list(
            executor.map(
                lambda _: service.update_status(device.device_id, "offline"),
                range(8),
            )
        )
    assert all(update.status == "offline" for update in updates)
    assert len(service.list_alerts()) == 1


def test_simulated_probe_result():
    result = asyncio.run(simulate_device_probe("RTR-101"))
    assert result.model_dump() == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }
