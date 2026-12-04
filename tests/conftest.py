import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import database
from app.db.database import get_session
from app.db.models import UserRow
from app.main import app
from app.security import create_access_token


@pytest.fixture
def isolated_session_factory(tmp_path, monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "isolated-test-signing-secret-not-for-production")
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'netpulse-test.db'}",
        connect_args={"check_same_thread": False},
    )
    test_session_factory = sessionmaker(
        bind=test_engine,
        autoflush=False,
        expire_on_commit=False,
    )
    monkeypatch.setattr(database, "engine", test_engine)
    monkeypatch.setattr(database, "SessionLocal", test_session_factory)
    database.create_tables()
    yield test_session_factory
    test_engine.dispose()


@pytest.fixture
def client(isolated_session_factory):
    with isolated_session_factory.begin() as session:
        user = UserRow(username="test-admin", hashed_password="unused", role="admin")
        session.add(user)
        session.flush()
        token = create_access_token(user.id)

    def override_get_session():
        session = isolated_session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_session] = override_get_session
    try:
        with TestClient(app) as test_client:
            test_client.headers["Authorization"] = f"Bearer {token}"
            yield test_client
    finally:
        app.dependency_overrides.clear()
