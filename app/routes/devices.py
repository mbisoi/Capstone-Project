"""Translate HTTP requests into service calls."""

from fastapi import APIRouter, Depends, Query, status
import structlog

from app.auth import get_current_user, require_admin
from app.dependencies import get_device_service
from app.logging_config import safe_device_id
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceSummary,
    DeviceStatus,
    DeviceType,
    ProbeResponse,
    StatusUpdate,
)
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe

router = APIRouter()
logger = structlog.get_logger("netpulse.routes")
DEFAULT_PAGE_SIZE = 20

NOT_FOUND = {404: {"description": "Device ID was not found."}}
CONFLICT = {409: {"description": "Device ID is already registered."}}


def get_probe_device(
    device_id: str,
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> DeviceResponse:
    return service.get(device_id)


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses=CONFLICT,
    tags=["Devices"],
    dependencies=[Depends(require_admin)],
)
def register_device(
    device: DeviceCreate,
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> DeviceResponse:
    """Register a router, switch or server."""
    logger.info(
        "device_registration_requested",
        device_id=safe_device_id(device.device_id),
    )
    return service.register(device)


@router.get(
    "/devices",
    response_model=list[DeviceResponse],
    tags=["Devices"],
    dependencies=[Depends(get_current_user)],
)
def list_devices(
    status: DeviceStatus | None = None,
    device_type: DeviceType | None = None,
    search: str | None = None,
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int | None = Query(default=None, ge=0),
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> list[DeviceResponse]:
    """List devices with optional filtering and pagination."""
    page_limit = (
        DEFAULT_PAGE_SIZE
        if offset is not None and limit is None
        else limit
    )
    return service.list(
        status=status,
        device_type=device_type,
        search=search,
        limit=page_limit,
        offset=offset or 0,
    )


@router.get(
    "/devices/summary",
    response_model=DeviceSummary,
    tags=["Devices"],
    dependencies=[Depends(get_current_user)],
)
def get_device_summary(
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> DeviceSummary:
    """Summarize device counts and registered device types."""
    return service.get_device_summary()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses=NOT_FOUND,
    tags=["Devices"],
    dependencies=[Depends(get_current_user)],
)
def get_device(
    device_id: str,
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> DeviceResponse:
    """Get one device by its ID."""
    return service.get(device_id)


@router.get(
    "/devices/{device_id}/probe",
    response_model=ProbeResponse,
    responses=NOT_FOUND,
    tags=["Devices"],
    dependencies=[Depends(get_current_user)],
)
async def probe_device(
    device: DeviceResponse = Depends(get_probe_device, scope="function"),
) -> ProbeResponse:
    """Simulate a non-invasive asynchronous device check."""
    return await simulate_device_probe(device.device_id)


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses=NOT_FOUND,
    tags=["Devices"],
    dependencies=[Depends(require_admin)],
)
def update_device_status(
    device_id: str,
    update: StatusUpdate,
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> DeviceResponse:
    """Update status; only an online-to-offline transition records an alert."""
    return service.update_status(device_id, update.status)


@router.get(
    "/alerts",
    response_model=list[AlertResponse],
    tags=["Alerts"],
    dependencies=[Depends(get_current_user)],
)
def list_alerts(
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> list[AlertResponse]:
    """List recorded offline-transition alerts."""
    return service.list_alerts()


@router.get("/health", response_model=dict[str, str], tags=["Health"])
def health() -> dict[str, str]:
    """Check that the application is running."""
    return {"status": "ok"}
