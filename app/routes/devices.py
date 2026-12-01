"""Translate HTTP requests into service calls."""

from fastapi import APIRouter, HTTPException, status

from app.models import AlertResponse, DeviceCreate, DeviceResponse, StatusUpdate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)

router = APIRouter()
repository = InMemoryDeviceRepository()
service = DeviceService(repository)

NOT_FOUND = {404: {"description": "Device ID was not found."}}
CONFLICT = {409: {"description": "Device ID is already registered."}}


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses=CONFLICT,
    tags=["Devices"],
)
def register_device(device: DeviceCreate) -> DeviceResponse:
    """Register a router, switch or server."""
    try:
        return service.register(device)
    except DeviceAlreadyExistsError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get("/devices", response_model=list[DeviceResponse], tags=["Devices"])
def list_devices() -> list[DeviceResponse]:
    """List all registered devices."""
    return service.list()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses=NOT_FOUND,
    tags=["Devices"],
)
def get_device(device_id: str) -> DeviceResponse:
    """Get one device by its ID."""
    try:
        return service.get(device_id)
    except DeviceNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses=NOT_FOUND,
    tags=["Devices"],
)
def update_device_status(device_id: str, update: StatusUpdate) -> DeviceResponse:
    """Update status; only an online-to-offline transition records an alert."""
    try:
        return service.update_status(device_id, update.status)
    except DeviceNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/alerts", response_model=list[AlertResponse], tags=["Alerts"])
def list_alerts() -> list[AlertResponse]:
    """List recorded offline-transition alerts."""
    return service.list_alerts()


@router.get("/health", response_model=dict[str, str], tags=["Health"])
def health() -> dict[str, str]:
    """Check that the application is running."""
    return {"status": "ok"}
