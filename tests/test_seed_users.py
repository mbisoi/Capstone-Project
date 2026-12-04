import pytest
from sqlalchemy import select

from app.db.models import UserRow
from app.security import verify_password
from scripts.seed_users import seed_users


def test_seed_is_idempotent_and_does_not_overwrite(isolated_session_factory):
    with isolated_session_factory.begin() as session:
        assert seed_users(session, "first-admin-password", "first-viewer-password") == (2, 0)
        assert seed_users(session, "other-admin-password", "other-viewer-password") == (0, 2)
        users = session.scalars(select(UserRow).order_by(UserRow.username)).all()
        assert [(user.username, user.role, user.is_active) for user in users] == [
            ("admin", "admin", True), ("viewer", "viewer", True)
        ]
        assert verify_password("first-admin-password", users[0].hashed_password)
        assert not verify_password("other-admin-password", users[0].hashed_password)


def test_seed_rejects_missing_or_placeholder_passwords(isolated_session_factory):
    with isolated_session_factory.begin() as session:
        for password in ("short", "replace-with-a-unique-admin-password"):
            with pytest.raises(ValueError):
                seed_users(session, password, "valid-viewer-password")
        assert session.scalars(select(UserRow)).all() == []
