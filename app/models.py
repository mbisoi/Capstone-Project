"""Validated API request and response models."""

from datetime import datetime
from ipaddress import IPv4Address
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

DeviceType = Literal["router", "switch", "server"]
DeviceStatus = Literal["online", "offline"]


class DeviceCreate(BaseModel):
    device_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=128)
    device_type: DeviceType
    ip_address: str
    status: DeviceStatus = "online"

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "device_id": "RTR-101",
                    "name": "Branch Router",
                    "device_type": "router",
                    "ip_address": "192.168.10.1",
                    "status": "online",
                }
            ]
        }
    )

    @field_validator("device_id", "name", mode="before")
    @classmethod
    def trim_text_fields(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("ip_address")
    @classmethod
    def validate_ipv4(cls, value: str) -> str:
        return str(IPv4Address(value))


class DeviceResponse(DeviceCreate):
    pass


class StatusUpdate(BaseModel):
    status: DeviceStatus

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"status": "offline"}]}
    )


class AlertResponse(BaseModel):
    device_id: str
    message: str
    timestamp: datetime


class DeviceSummary(BaseModel):
    total_devices: int
    online_count: int
    offline_count: int
    device_types: list[DeviceType]


class DeviceTypeAnalytics(BaseModel):
    device_type: DeviceType
    total: int
    online: int
    offline: int


class DeviceAlertCount(BaseModel):
    device_id: str
    name: str
    alert_count: int


class LatestDeviceAlert(BaseModel):
    id: int
    device_id: str
    name: str
    message: str
    timestamp: datetime


class DeviceAnalytics(BaseModel):
    total_devices: int
    online_devices: int
    offline_devices: int
    devices_by_type: list[DeviceTypeAnalytics]
    total_alerts: int
    alerts_per_device: list[DeviceAlertCount]
    repeated_alert_devices: list[DeviceAlertCount]
    latest_alerts: list[LatestDeviceAlert]


class ProbeResponse(BaseModel):
    device_id: str
    reachable: bool
    simulated: bool
