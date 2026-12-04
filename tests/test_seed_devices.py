from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import (
    SQLAlchemyDeviceRepository,
)
from app.services.device_service import DeviceService
from scripts.seed_devices import seed_devices


def test_seed_is_idempotent_and_preserves_existing_device(
    isolated_session_factory,
):
    original = DeviceCreate(
        device_id="EXISTING-001",
        name="Existing Office Server",
        device_type="server",
        ip_address="192.168.1.50",
        status="offline",
    )

    with isolated_session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(original)

        assert seed_devices(session) == (15, 0)
        assert seed_devices(session) == (0, 15)

        devices = service.list()
        assert len(devices) == 16
        assert service.get(original.device_id).model_dump() == original.model_dump()
        assert sum(device.status == "online" for device in devices) == 11
        assert sum(device.status == "offline" for device in devices) == 5
