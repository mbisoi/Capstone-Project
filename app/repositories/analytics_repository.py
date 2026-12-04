"""Read-only SQLite analytics queries."""

from datetime import timezone

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.db.models import AlertRow, DeviceRow
from app.models import (
    DeviceAlertCount,
    DeviceAnalytics,
    DeviceTypeAnalytics,
    LatestDeviceAlert,
)


class AnalyticsRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_device_analytics(self) -> DeviceAnalytics:
        device_totals = self._session.execute(
            select(
                func.count(DeviceRow.device_id),
                func.count(DeviceRow.device_id).filter(DeviceRow.status == "online"),
                func.count(DeviceRow.device_id).filter(DeviceRow.status == "offline"),
            )
        ).one()

        grouped_devices = self._session.execute(
            select(
                DeviceRow.device_type,
                func.count(DeviceRow.device_id),
                func.count(DeviceRow.device_id).filter(DeviceRow.status == "online"),
                func.count(DeviceRow.device_id).filter(DeviceRow.status == "offline"),
            )
            .group_by(DeviceRow.device_type)
            .order_by(DeviceRow.device_type)
        ).all()

        alert_count = func.count(AlertRow.id)
        alerts_per_device = self._session.execute(
            select(DeviceRow.device_id, DeviceRow.name, alert_count)
            .outerjoin(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .order_by(DeviceRow.device_id)
        ).all()

        repeated_alerts = self._session.execute(
            select(DeviceRow.device_id, DeviceRow.name, alert_count)
            .join(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(DeviceRow.device_id, DeviceRow.name)
            .having(alert_count > 1)
            .order_by(alert_count.desc(), DeviceRow.device_id)
        ).all()

        newer = aliased(AlertRow)
        newer_alert_exists = (
            select(newer.id)
            .where(
                and_(
                    newer.device_id == AlertRow.device_id,
                    or_(
                        newer.timestamp > AlertRow.timestamp,
                        and_(
                            newer.timestamp == AlertRow.timestamp,
                            newer.id > AlertRow.id,
                        ),
                    ),
                )
            )
            .exists()
        )
        latest_alerts = self._session.execute(
            select(AlertRow, DeviceRow.name)
            .join(DeviceRow, DeviceRow.device_id == AlertRow.device_id)
            .where(~newer_alert_exists)
            .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
        ).all()

        return DeviceAnalytics(
            total_devices=device_totals[0],
            online_devices=device_totals[1],
            offline_devices=device_totals[2],
            devices_by_type=[
                DeviceTypeAnalytics(
                    device_type=kind, total=total, online=online, offline=offline
                )
                for kind, total, online, offline in grouped_devices
            ],
            total_alerts=self._session.execute(
                select(func.count(AlertRow.id))
            ).scalar_one(),
            alerts_per_device=[
                DeviceAlertCount(device_id=device_id, name=name, alert_count=count)
                for device_id, name, count in alerts_per_device
            ],
            repeated_alert_devices=[
                DeviceAlertCount(device_id=device_id, name=name, alert_count=count)
                for device_id, name, count in repeated_alerts
            ],
            latest_alerts=[
                LatestDeviceAlert(
                    id=alert.id,
                    device_id=alert.device_id,
                    name=name,
                    message=alert.message,
                    timestamp=(
                        alert.timestamp.replace(tzinfo=timezone.utc)
                        if alert.timestamp.tzinfo is None
                        else alert.timestamp
                    ),
                )
                for alert, name in latest_alerts
            ],
        )
