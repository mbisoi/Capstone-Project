from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.db.models import AlertRow
from app.repositories.analytics_repository import AnalyticsRepository
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from scripts.seed_demo_alerts import DEMO_ALERTS, cleanup_demo_alerts, seed_demo_alerts
from scripts.seed_devices import seed_devices


def test_demo_alert_seed_cleanup_and_reseed_preserve_existing_data(
    isolated_session_factory,
):
    with isolated_session_factory.begin() as session:
        seed_devices(session)
        repository = SQLAlchemyDeviceRepository(session)
        original_devices = [device.model_dump() for device in repository.list_devices()]
        existing = AlertRow(
            device_id="DEMO-CISCO-CORE-ROUTER-01",
            message="[DEMO] An existing alert unrelated to Hands-on 7",
            timestamp=datetime(2020, 1, 1, tzinfo=timezone.utc),
        )
        session.add(existing)
        session.flush()
        original_id = existing.id

        inserted, skipped = seed_demo_alerts(session)
        assert len(inserted) == 4
        assert skipped == []
        assert seed_demo_alerts(session) == ([], inserted)

        analytics = AnalyticsRepository(session).get_device_analytics()
        assert analytics.total_alerts == 5
        assert [
            (item.device_id, item.alert_count)
            for item in analytics.repeated_alert_devices
        ] == [("DEMO-CISCO-CORE-ROUTER-01", 3)]
        router_latest = next(
            item for item in analytics.latest_alerts
            if item.device_id == "DEMO-CISCO-CORE-ROUTER-01"
        )
        assert router_latest.id == inserted[1]

        assert sorted(cleanup_demo_alerts(session)) == sorted(inserted)
        assert cleanup_demo_alerts(session) == []
        assert [row.id for row in session.scalars(select(AlertRow)).all()] == [
            original_id
        ]
        assert [device.model_dump() for device in repository.list_devices()] == original_devices
        assert len(seed_demo_alerts(session)[0]) == 4


def test_missing_device_aborts_seed_without_partial_alerts(isolated_session_factory):
    with isolated_session_factory.begin() as session:
        with pytest.raises(ValueError, match="Expected exactly one device"):
            seed_demo_alerts(session)
        assert session.scalars(select(AlertRow)).all() == []


def test_conflicting_marker_rolls_back_seed(isolated_session_factory):
    with isolated_session_factory.begin() as session:
        seed_devices(session)
        session.add(
            AlertRow(
                device_id="DEMO-BRANCH-SWITCH-03",
                message=DEMO_ALERTS[1].message,
                timestamp=datetime(2020, 1, 1, tzinfo=timezone.utc),
            )
        )

    with pytest.raises(ValueError, match="marker conflict"):
        with isolated_session_factory.begin() as session:
            seed_demo_alerts(session)

    with isolated_session_factory() as session:
        alerts = session.scalars(select(AlertRow)).all()
        assert len(alerts) == 1
        assert alerts[0].message == DEMO_ALERTS[1].message
