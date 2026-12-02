"""Device lifecycle rules, independent of HTTP."""

from __future__ import annotations

from threading import RLock

from app.events import create_offline_alert
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummary,
)
from app.repositories.contracts import DeviceRepository


class DeviceAlreadyExistsError(Exception):
    pass


class DeviceNotFoundError(Exception):
    pass


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self.repository = repository
        self._lock = RLock()

    def register(self, device: DeviceCreate) -> DeviceResponse:
        with self._lock:
            if self.repository.get_device(device.device_id) is not None:
                raise DeviceAlreadyExistsError(
                    f"Device '{device.device_id}' already exists."
                )
            return self.repository.add_device(device)

    def list(self) -> list[DeviceResponse]:
        with self._lock:
            return self.repository.list_devices()

    def get_device_summary(self) -> DeviceSummary:
        with self._lock:
            devices = self.repository.list_devices()
            status_counts = {"online": 0, "offline": 0}
            for device in devices:
                status_counts[device.status] += 1
            device_types = sorted({device.device_type for device in devices})
            return DeviceSummary(
                total_devices=len(devices),
                online_count=status_counts["online"],
                offline_count=status_counts["offline"],
                device_types=device_types,
            )

    def get(self, device_id: str) -> DeviceResponse:
        with self._lock:
            device = self.repository.get_device(device_id)
            if device is None:
                raise DeviceNotFoundError(f"Device '{device_id}' was not found.")
            return device

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> DeviceResponse:
        # Keep the read, update and event atomic across request threads.
        with self._lock:
            previous = self.get(device_id)
            updated = self.repository.update_status(device_id, status)
            if previous.status == "online" and updated.status == "offline":
                create_offline_alert(self.repository, device_id)
            return updated

    def list_alerts(self) -> list[AlertResponse]:
        with self._lock:
            return self.repository.list_alerts()
