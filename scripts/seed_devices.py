"""Idempotently add the Hands-on 5 demo devices to the app database."""

from pathlib import Path
import re
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.database import SessionLocal, create_tables
from app.db.models import DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import (
    SQLAlchemyDeviceRepository,
)
from app.services.device_service import DeviceService

DEMO_ROWS = (
    ("Cisco-Core-Router-01", "router", "192.168.60.11", "online"),
    ("Branch-Router-02", "router", "192.168.60.12", "offline"),
    ("Office-Router-03", "router", "192.168.60.13", "online"),
    ("Edge-Router-04", "router", "192.168.60.14", "online"),
    ("Lab-Router-05", "router", "192.168.60.15", "offline"),
    ("Cisco-Edge-Switch-01", "switch", "10.20.60.21", "online"),
    ("Floor-Switch-02", "switch", "10.20.60.22", "online"),
    ("Branch-Switch-03", "switch", "10.20.60.23", "offline"),
    ("Lab-Switch-04", "switch", "10.20.60.24", "online"),
    ("Access-Switch-05", "switch", "10.20.60.25", "online"),
    ("App-Server-01", "server", "172.16.60.31", "online"),
    ("Database-Server-02", "server", "172.16.60.32", "online"),
    ("Backup-Server-03", "server", "172.16.60.33", "offline"),
    ("File-Server-04", "server", "172.16.60.34", "online"),
    ("Monitoring-Server-05", "server", "172.16.60.35", "online"),
)


def _device_id(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-").upper()
    return f"DEMO-{slug}"


def seed_devices(session: Session) -> tuple[int, int]:
    """Return inserted and skipped counts without changing existing records."""
    service = DeviceService(SQLAlchemyDeviceRepository(session))
    inserted = 0
    skipped = 0

    for name, device_type, ip_address, status in DEMO_ROWS:
        device_id = _device_id(name)
        existing = session.scalar(
            select(DeviceRow.device_id).where(
                or_(
                    DeviceRow.device_id == device_id,
                    DeviceRow.name == name,
                    DeviceRow.ip_address == ip_address,
                )
            )
        )
        if existing is not None:
            skipped += 1
            continue

        service.register(
            DeviceCreate(
                device_id=device_id,
                name=name,
                device_type=device_type,
                ip_address=ip_address,
                status=status,
            )
        )
        inserted += 1

    return inserted, skipped


def main() -> None:
    create_tables()
    with SessionLocal.begin() as session:
        inserted, skipped = seed_devices(session)
    print(f"Inserted: {inserted}; skipped: {skipped}")


if __name__ == "__main__":
    main()
