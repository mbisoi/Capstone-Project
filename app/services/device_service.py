"""Device lifecycle rules, independent of HTTP."""

from __future__ import annotations

from threading import RLock

from app.events import create_offline_alert
from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceStatus
from app.repositories.device_repository import InMemoryDeviceRepository


class DeviceAlreadyExistsError(Exception):
    pass


class DeviceNotFoundError(Exception):
    pass


class DeviceService:
    def __init__(self, repository: InMemoryDeviceRepository) -> None:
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
