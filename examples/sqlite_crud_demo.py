"""Demonstrate SQLite CRUD using a disposable database.

Run with: python -m examples.sqlite_crud_demo
"""

from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base
from app.db.models import DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import (
    SQLAlchemyDeviceRepository,
)


def main() -> None:
    with TemporaryDirectory() as temporary_directory:
        database_path = Path(temporary_directory) / "crud-demo.db"
        engine = create_engine(
            f"sqlite:///{database_path}",
            connect_args={"check_same_thread": False},
        )
        Base.metadata.create_all(bind=engine)
        session_factory = sessionmaker(
            bind=engine,
            autoflush=False,
            expire_on_commit=False,
        )

        device = DeviceCreate(
            device_id="DEMO-001",
            name="CRUD Demo Router",
            device_type="router",
            ip_address="192.168.50.1",
        )
        with session_factory.begin() as session:
            created = SQLAlchemyDeviceRepository(session).add_device(device)
        print(f"CREATE: registered {created.device_id}")

        with session_factory() as session:
            read = SQLAlchemyDeviceRepository(session).get_device(
                device.device_id
            )
        print(f"READ: found {read.name}")

        with session_factory.begin() as session:
            updated = SQLAlchemyDeviceRepository(session).update_status(
                device.device_id, "offline"
            )
        print(f"UPDATE: changed status to {updated.status}")

        with session_factory.begin() as session:
            row = session.get(DeviceRow, device.device_id)
            session.delete(row)
        print(f"DELETE: removed {device.device_id} from the temporary database")
        engine.dispose()


if __name__ == "__main__":
    main()
