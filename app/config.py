"""Local authentication and browser-origin configuration."""

import os
from pathlib import Path
import secrets
from threading import Lock

from dotenv import dotenv_values, load_dotenv, set_key

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
JWT_ALGORITHM = "HS256"
TOKEN_EXPIRY_MINUTES = 30
CORS_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")
_secret_lock = Lock()


def get_jwt_secret() -> str:
    with _secret_lock:
        load_dotenv(ENV_PATH, override=False)
        secret = os.environ.get("JWT_SECRET_KEY")
        if secret is None:
            secret = dotenv_values(ENV_PATH).get("JWT_SECRET_KEY")
        if secret is None:
            secret = secrets.token_urlsafe(48)
            set_key(ENV_PATH, "JWT_SECRET_KEY", secret)
        if len(secret) < 32 or secret == "replace-with-a-strong-random-secret":
            raise RuntimeError("JWT_SECRET_KEY must be a strong, non-placeholder secret.")
        return secret
