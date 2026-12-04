from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.db.models import UserRow
from app.schemas import LoginRequest, TokenResponse, UserResponse


def test_username_is_unique_and_role_is_constrained(isolated_session_factory):
    with isolated_session_factory.begin() as session:
        session.add(
            UserRow(username="admin", hashed_password="example-hash", role="admin")
        )

    with pytest.raises(IntegrityError):
        with isolated_session_factory.begin() as session:
            session.add(
                UserRow(username="admin", hashed_password="other-hash", role="viewer")
            )

    with pytest.raises(IntegrityError):
        with isolated_session_factory.begin() as session:
            session.add(
                UserRow(username="other", hashed_password="example-hash", role="owner")
            )


def test_user_response_excludes_hash_and_returns_utc(isolated_session_factory):
    before = datetime.now(timezone.utc)
    with isolated_session_factory.begin() as session:
        session.add(
            UserRow(username="viewer", hashed_password="example-hash", role="viewer")
        )

    with isolated_session_factory() as session:
        user = session.query(UserRow).filter_by(username="viewer").one()
        response = UserResponse.model_validate(user)

    assert response.is_active is True
    assert response.created_at.utcoffset() == timedelta(0)
    assert before <= response.created_at <= datetime.now(timezone.utc)
    assert "hashed_password" not in response.model_dump()
    assert "example-hash" not in response.model_dump_json()


def test_login_request_masks_password_and_rejects_empty_fields():
    request = LoginRequest(username="viewer", password="example-password")
    assert "example-password" not in repr(request)
    with pytest.raises(ValidationError):
        LoginRequest(username="", password="")


def test_response_schemas_reject_invalid_roles_and_token_types():
    with pytest.raises(ValidationError):
        UserResponse(
            id=1,
            username="viewer",
            role="owner",
            is_active=True,
            created_at=datetime.now(timezone.utc),
        )
    with pytest.raises(ValidationError):
        TokenResponse(access_token="example-token", token_type="basic")
