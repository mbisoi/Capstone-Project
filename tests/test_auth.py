from datetime import datetime, timedelta, timezone

import jwt
import pytest
from app.config import JWT_ALGORITHM, get_jwt_secret
from app.db.models import UserRow
from app.security import create_access_token, hash_password


@pytest.fixture
def auth_users(isolated_session_factory):
    with isolated_session_factory.begin() as session:
        admin = UserRow(username="admin", hashed_password=hash_password("admin-example-password"), role="admin")
        viewer = UserRow(username="viewer", hashed_password=hash_password("viewer-example-password"), role="viewer")
        session.add_all([admin, viewer])
        session.flush()
        return admin.id, viewer.id


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_login_profile_and_generic_failures(client, auth_users):
    response = client.post("/auth/login", json={"username": "admin", "password": "admin-example-password"})
    assert response.status_code == 200
    token = response.json()["access_token"]
    profile = client.get("/auth/me", headers=auth(token))
    assert profile.status_code == 200
    assert profile.json()["username"] == "admin"
    assert profile.json()["role"] == "admin"
    assert "hashed_password" not in profile.json()
    for username, password in (("admin", "incorrect"), ("missing", "incorrect")):
        failed = client.post("/auth/login", json={"username": username, "password": password})
        assert failed.status_code == 401
        assert failed.headers["www-authenticate"] == "Bearer"
        assert failed.json() == {"detail": "Invalid authentication credentials."}
    malformed = client.post("/auth/login", json={"username": "admin", "password": ["sensitive-marker"]})
    assert malformed.status_code == 422
    assert "sensitive-marker" not in malformed.text


def test_protected_routes_and_roles(client, auth_users):
    admin_id, viewer_id = auth_users
    viewer = auth(create_access_token(viewer_id))
    admin = auth(create_access_token(admin_id))
    payload = {"device_id": "TEST-1", "name": "Test", "device_type": "router", "ip_address": "192.0.2.1"}
    for path in ("/devices", "/devices/summary", "/devices/TEST-1", "/devices/TEST-1/probe", "/alerts", "/analytics/devices", "/auth/me"):
        response = client.get(path, headers={"Authorization": ""})
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
    assert client.post("/devices", json=payload, headers=viewer).status_code == 403
    assert client.post("/devices", json=payload, headers=admin).status_code == 201
    assert client.get("/devices", headers=viewer).status_code == 200
    assert client.get("/devices/TEST-1/probe", headers=viewer).status_code == 200
    assert client.patch("/devices/TEST-1/status", json={"status": "offline"}, headers=viewer).status_code == 403
    assert client.patch("/devices/TEST-1/status", json={"status": "offline"}, headers=admin).status_code == 200
    assert len(client.get("/alerts", headers=viewer).json()) == 1


def test_invalid_expired_and_tampered_tokens(client, auth_users):
    now = datetime.now(timezone.utc)
    valid_payload = {"sub": str(auth_users[0]), "iat": now, "exp": now + timedelta(minutes=5)}
    tokens = [
        "invalid",
        jwt.encode(valid_payload, "other-secret-not-the-real-signing-key", algorithm=JWT_ALGORITHM),
        jwt.encode({**valid_payload, "exp": now - timedelta(seconds=1)}, get_jwt_secret(), algorithm=JWT_ALGORITHM),
        jwt.encode({"sub": str(auth_users[0]), "exp": now + timedelta(minutes=5)}, get_jwt_secret(), algorithm=JWT_ALGORITHM),
    ]
    for token in tokens:
        response = client.get("/devices", headers=auth(token))
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"


def test_current_user_role_and_active_state_are_rechecked(client, auth_users, isolated_session_factory):
    user_id = auth_users[0]
    headers = auth(create_access_token(user_id))
    with isolated_session_factory.begin() as session:
        session.get(UserRow, user_id).role = "viewer"
    assert client.post("/devices", json={}, headers=headers).status_code == 403
    with isolated_session_factory.begin() as session:
        session.get(UserRow, user_id).is_active = False
    assert client.get("/auth/me", headers=headers).status_code == 401
    with isolated_session_factory.begin() as session:
        session.delete(session.get(UserRow, user_id))
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_malformed_hash_and_inactive_login_fail_safely(client, isolated_session_factory):
    with isolated_session_factory.begin() as session:
        session.add_all([
            UserRow(username="broken", hashed_password="$argon2id$broken", role="admin"),
            UserRow(username="inactive", hashed_password=hash_password("inactive-example-password"), role="viewer", is_active=False),
        ])
    for username, password in (("broken", "anything"), ("inactive", "inactive-example-password")):
        assert client.post("/auth/login", json={"username": username, "password": password}).status_code == 401


def test_cors_headers_validation_and_log_redaction(client, auth_users, caplog):
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        response = client.options("/devices", headers={"Origin": origin, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"})
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    denied = client.options("/devices", headers={"Origin": "https://example.invalid", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in denied.headers
    assert client.post("/devices", json={"device_id": " ", "name": "Name", "device_type": "router", "ip_address": "192.0.2.1"}).status_code == 422
    client.post("/auth/login", json={"username": "missing", "password": "log-redaction-marker"})
    assert "log-redaction-marker" not in "\n".join(record.getMessage() for record in caplog.records)
