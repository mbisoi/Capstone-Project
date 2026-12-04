"""Configure structured application logging once at startup."""

import logging
import re
from typing import Any

import structlog
from structlog.processors import JSONRenderer, TimeStamper

REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_configured = False


def safe_device_id(device_id: str) -> str:
    if REQUEST_ID_PATTERN.fullmatch(device_id):
        return device_id
    return "invalid"


def redact_sensitive_fields(
    _: Any, __: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    sensitive_names = {"password", "token", "api_key", "authorization", "secret"}
    for key in event_dict:
        if key.casefold() in sensitive_names:
            event_dict[key] = "***"
    return event_dict


def configure_logging() -> None:
    global _configured
    if _configured:
        return

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger().setLevel(logging.INFO)
    logging.getLogger("netpulse").setLevel(logging.INFO)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            TimeStamper(fmt="iso", utc=True, key="timestamp"),
            redact_sensitive_fields,
            JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    _configured = True
