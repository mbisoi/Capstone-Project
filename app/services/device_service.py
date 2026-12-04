"""Device lifecycle rules, independent of HTTP."""

from __future__ import annotations

from threading import RLock

import structlog

from app.events import create_offline_alert
from app.logging_config import safe_device_id
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummary,
    DeviceType,
)
from app.repositories.contracts import DeviceRepository

logger = structlog.get_logger("netpulse.service")


class DeviceAlreadyExistsError(Exception):
    def __init__(self, device_id: str) -> None:
        self.device_id = device_id
        super().__init__(f"Device '{device_id}' already exists.")


class DeviceNotFoundError(Exception):
    def __init__(self, device_id: str) -> None:
        self.device_id = device_id
        super().__init__(f"Device '{device_id}' was not found.")


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self.repository = repository
        self._lock = RLock()

    def register(self, device: DeviceCreate) -> DeviceResponse:
        with self._lock:
            if self.repository.get_device(device.device_id) is not None:
                raise DeviceAlreadyExistsError(device.device_id)
            registered = self.repository.add_device(device)
            logger.info(
                "device_registered",
                device_id=safe_device_id(registered.device_id),
            )
            return registered

    def list(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[DeviceResponse]:
        with self._lock:
            devices = self.repository.list_devices()
            if status is not None:
                devices = [device for device in devices if device.status == status]
            if device_type is not None:
                devices = [
                    device
                    for device in devices
                    if device.device_type == device_type
                ]
            query = search.strip().casefold() if search else ""
            if query:
                devices = [
                    device
                    for device in devices
                    if any(
                        query in value.casefold()
                        for value in (
                            device.device_id,
                            device.name,
                            device.device_type,
                            device.ip_address,
                        )
                    )
                ]
            devices.sort(key=lambda device: device.device_id)
            if limit is None:
                return devices[offset:]
            return devices[offset : offset + limit]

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
                raise DeviceNotFoundError(device_id)
            return device

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> DeviceResponse:
        # Keep the read, update and event atomic across request threads.
        with self._lock:
            previous = self.get(device_id)
            updated = self.repository.update_status(device_id, status)
            if previous.status != updated.status:
                logger.info(
                    "device_status_changed",
                    device_id=safe_device_id(updated.device_id),
                    previous_status=previous.status,
                    status=updated.status,
                )
            if previous.status == "online" and updated.status == "offline":
                create_offline_alert(self.repository, device_id)
            return updated

    def list_alerts(self) -> list[AlertResponse]:
        with self._lock:
            return self.repository.list_alerts()
