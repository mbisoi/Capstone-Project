"""Seed or remove only the explicitly marked Hands-on 7 demo alerts."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import NamedTuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import SessionLocal, engine
from app.db.models import AlertRow, DeviceRow


class DemoAlert(NamedTuple):
    name: str
    ip_address: str
    message: str


DEMO_ALERTS = (
    DemoAlert(
        "Cisco-Core-Router-01",
        "192.168.60.11",
        "[NetPulse Hands-on 7 DEMO alert 1/4] Router connection interrupted.",
    ),
    DemoAlert(
        "Cisco-Core-Router-01",
        "192.168.60.11",
        "[NetPulse Hands-on 7 DEMO alert 2/4] Router connection interrupted again.",
    ),
    DemoAlert(
        "Branch-Switch-03",
        "10.20.60.23",
        "[NetPulse Hands-on 7 DEMO alert 3/4] Switch connection interrupted.",
    ),
    DemoAlert(
        "Backup-Server-03",
        "172.16.60.33",
        "[NetPulse Hands-on 7 DEMO alert 4/4] Server connection interrupted.",
    ),
)


def _resolve_demo_devices(session: Session) -> dict[tuple[str, str], str]:
    devices = {}
    for spec in DEMO_ALERTS:
        key = (spec.name, spec.ip_address)
        if key in devices:
            continue
        ids = session.scalars(
            select(DeviceRow.device_id).where(
                DeviceRow.name == spec.name,
                DeviceRow.ip_address == spec.ip_address,
            )
        ).all()
        if len(ids) != 1:
            raise ValueError(
                f"Expected exactly one device named {spec.name!r} with IP "
                f"{spec.ip_address}; found {len(ids)}. No alerts were changed."
            )
        devices[key] = ids[0]
    return devices


def seed_demo_alerts(session: Session) -> tuple[list[int], list[int]]:
    """Insert missing marked alerts; return inserted and existing alert IDs."""
    devices = _resolve_demo_devices(session)
    inserted = []
    skipped = []
    missing = []
    for spec in DEMO_ALERTS:
        device_id = devices[(spec.name, spec.ip_address)]
        existing = session.scalars(
            select(AlertRow).where(AlertRow.message == spec.message)
        ).all()
        if existing:
            if len(existing) != 1 or existing[0].device_id != device_id:
                raise ValueError(
                    f"Demo alert marker conflict: {spec.message!r}. "
                    "No alerts were changed."
                )
            skipped.append(existing[0].id)
            continue
        missing.append((spec, device_id))

    for spec, device_id in missing:
        alert = AlertRow(
            device_id=device_id,
            message=spec.message,
            timestamp=datetime.now(timezone.utc),
        )
        session.add(alert)
        session.flush()
        inserted.append(alert.id)
    return inserted, skipped


def cleanup_demo_alerts(session: Session) -> list[int]:
    """Remove only exact demo messages attached to their intended devices."""
    devices = _resolve_demo_devices(session)
    deleted = []
    for spec in DEMO_ALERTS:
        device_id = devices[(spec.name, spec.ip_address)]
        rows = session.scalars(
            select(AlertRow).where(
                AlertRow.device_id == device_id,
                AlertRow.message == spec.message,
            )
        ).all()
        for alert in rows:
            deleted.append(alert.id)
            session.delete(alert)
    session.flush()
    return deleted


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cleanup", action="store_true", help="remove only these marked demo alerts"
    )
    args = parser.parse_args()

    database_path = engine.url.database
    if database_path is None or not Path(database_path).is_file():
        parser.error("The existing SQLite database was not found; run from the project root.")

    with SessionLocal.begin() as session:
        if args.cleanup:
            deleted = cleanup_demo_alerts(session)
        else:
            inserted, skipped = seed_demo_alerts(session)

    if args.cleanup:
        print(f"Removed: {len(deleted)}; demo alert IDs: {deleted}")
    else:
        print(f"Inserted: {len(inserted)}; skipped: {len(skipped)}")
        print(f"Inserted alert IDs: {inserted}; existing alert IDs: {skipped}")


if __name__ == "__main__":
    main()
