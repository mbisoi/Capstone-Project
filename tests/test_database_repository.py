import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import get_session
from app.events import create_offline_alert
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import (
    SQLAlchemyDeviceRepository,
)
from app.services.device_service import DeviceService


def test_device_and_alert_persist_after_engine_restart(
    isolated_session_factory,
):
    device = DeviceCreate(
        device_id="RTR-201",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
    )
    with isolated_session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(device)
        service.update_status(device.device_id, "offline")
        assert len(service.list_alerts()) == 1

    original_engine = isolated_session_factory.kw["bind"]
    database_url = original_engine.url
    original_engine.dispose()
    restarted_engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
    )
    restarted_session_factory = sessionmaker(
        bind=restarted_engine,
        autoflush=False,
        expire_on_commit=False,
    )
    try:
        with restarted_session_factory() as session:
            repository = SQLAlchemyDeviceRepository(session)
            persisted_device = repository.get_device(device.device_id)
            assert persisted_device is not None
            assert persisted_device.status == "offline"
            alerts = repository.list_alerts()
            assert len(alerts) == 1
            assert alerts[0].device_id == device.device_id
            assert alerts[0].timestamp.utcoffset().total_seconds() == 0
    finally:
        restarted_engine.dispose()


def test_failed_unit_of_work_rolls_back_status_and_alert(
    isolated_session_factory,
):
    device = DeviceCreate(
        device_id="RTR-202",
        name="Backup Router",
        device_type="router",
        ip_address="192.168.10.2",
    )
    with isolated_session_factory.begin() as session:
        SQLAlchemyDeviceRepository(session).add_device(device)

    unit_of_work = get_session()
    session = next(unit_of_work)
    repository = SQLAlchemyDeviceRepository(session)
    repository.update_status(device.device_id, "offline")
    create_offline_alert(repository, device.device_id)

    with pytest.raises(RuntimeError, match="forced rollback"):
        unit_of_work.throw(RuntimeError("forced rollback"))

    with isolated_session_factory() as verification_session:
        verification_repository = SQLAlchemyDeviceRepository(
            verification_session
        )
        persisted_device = verification_repository.get_device(device.device_id)
        assert persisted_device is not None
        assert persisted_device.status == "online"
        assert verification_repository.list_alerts() == []
