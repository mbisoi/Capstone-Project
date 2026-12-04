"""Create local demo accounts without changing existing users."""

import argparse
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import ENV_PATH
from app.db.database import SessionLocal, engine
from app.db.models import UserRow
from app.security import hash_password


def seed_users(session: Session, admin_password: str, viewer_password: str) -> tuple[int, int]:
    passwords = (admin_password, viewer_password)
    if any(len(value) < 12 or value.startswith("replace-with-") for value in passwords):
        raise ValueError("Both demo passwords must be non-placeholder values of at least 12 characters.")

    inserted = 0
    skipped = 0
    for username, role, password in (
        ("admin", "admin", admin_password),
        ("viewer", "viewer", viewer_password),
    ):
        existing = session.scalar(select(UserRow).where(UserRow.username == username))
        if existing is not None:
            skipped += 1
            continue
        session.add(
            UserRow(
                username=username,
                role=role,
                hashed_password=hash_password(password),
                is_active=True,
            )
        )
        inserted += 1
    session.flush()
    return inserted, skipped


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    database_path = engine.url.database
    if database_path is None or not Path(database_path).is_file():
        parser.error("The existing SQLite database was not found; run from the project root.")
    if not ENV_PATH.is_file():
        parser.error("Set demo passwords in the local .env file first.")
    values = dotenv_values(ENV_PATH)
    admin_password = values.get("DEMO_ADMIN_PASSWORD")
    viewer_password = values.get("DEMO_VIEWER_PASSWORD")
    if not admin_password or not viewer_password:
        parser.error("Set DEMO_ADMIN_PASSWORD and DEMO_VIEWER_PASSWORD in the local .env file.")
    try:
        with SessionLocal.begin() as session:
            inserted, skipped = seed_users(session, admin_password, viewer_password)
    except ValueError as error:
        parser.error(str(error))
    print(f"Inserted: {inserted}; skipped: {skipped}")


if __name__ == "__main__":
    main()
