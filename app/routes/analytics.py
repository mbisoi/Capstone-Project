"""Read-only analytics endpoints."""

from fastapi import APIRouter, Depends

from app.auth import get_current_user
from app.dependencies import get_analytics_service
from app.models import DeviceAnalytics
from app.services.analytics_service import AnalyticsService

router = APIRouter()


@router.get(
    "/analytics/devices",
    response_model=DeviceAnalytics,
    tags=["Analytics"],
    dependencies=[Depends(get_current_user)],
)
def get_device_analytics(
    service: AnalyticsService = Depends(get_analytics_service, scope="function"),
) -> DeviceAnalytics:
    """Summarize device health and alert history."""
    return service.get_device_analytics()
