"""Run with: python -m uvicorn app.main:app --reload --port 8001."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import time
import traceback
import uuid

import structlog
from fastapi import FastAPI
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response
from starlette.requests import Request

from app.db.database import create_tables
from app.config import CORS_ORIGINS, get_jwt_secret
from app.logging_config import (
    REQUEST_ID_PATTERN,
    configure_logging,
    safe_device_id,
)
from app.routes.devices import router
from app.routes.analytics import router as analytics_router
from app.routes.auth import router as auth_router
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
)

logger = structlog.get_logger("netpulse.middleware")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    get_jwt_secret()
    create_tables()
    yield


app = FastAPI(
    title="NetPulse",
    version="1.0.0",
    description=(
        "A layered network device monitoring lab using local SQLite storage. "
        "Device probes are simulated and do not contact real devices."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(CORS_ORIGINS),
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


def add_security_headers(response: Response) -> None:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"


@app.middleware("http")
async def request_context_middleware(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    structlog.contextvars.clear_contextvars()
    supplied_id = request.headers.get("X-Request-ID", "")
    request_id = (
        supplied_id
        if REQUEST_ID_PATTERN.fullmatch(supplied_id)
        else uuid.uuid4().hex
    )
    request.state.request_id = request_id
    structlog.contextvars.bind_contextvars(request_id=request_id)
    started_at = time.perf_counter()
    response = None
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        add_security_headers(response)
        return response
    except Exception as error:
        logger.exception(
            "request_failed",
            exc_info=False,
            exception_type=type(error).__name__,
            stack_trace=[
                f"{frame.filename}:{frame.lineno} in {frame.name}"
                for frame in traceback.extract_tb(error.__traceback__)
            ],
        )
        raise
    finally:
        route = request.scope.get("route")
        route_path = getattr(route, "path", None)
        path = route_path or request.url.path
        logger.info(
            "request_completed",
            method=request.method,
            path=path,
            status_code=status_code,
            duration_ms=round((time.perf_counter() - started_at) * 1000, 2),
        )
        structlog.contextvars.clear_contextvars()


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
    request: Request, error: DeviceAlreadyExistsError
) -> JSONResponse:
    logger.warning(
        "device_already_exists",
        error_type=type(error).__name__,
        device_id=safe_device_id(error.device_id),
    )
    return JSONResponse(status_code=409, content={"detail": str(error)})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(
    request: Request, error: DeviceNotFoundError
) -> JSONResponse:
    logger.warning(
        "device_not_found",
        error_type=type(error).__name__,
        device_id=safe_device_id(error.device_id),
    )
    return JSONResponse(status_code=404, content={"detail": str(error)})


@app.exception_handler(Exception)
async def unexpected_error_handler(
    request: Request, error: Exception
) -> PlainTextResponse:
    response = PlainTextResponse(
        "Internal Server Error",
        status_code=500,
        headers={"X-Request-ID": request.state.request_id},
    )
    add_security_headers(response)
    return response


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request, error: RequestValidationError
) -> Response:
    if request.url.path == "/auth/login":
        return JSONResponse(status_code=422, content={"detail": "Invalid login request."})
    return await request_validation_exception_handler(request, error)


app.include_router(router)
app.include_router(analytics_router)
app.include_router(auth_router)
