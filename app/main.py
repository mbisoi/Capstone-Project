"""Run with: python -m uvicorn app.main:app --reload."""

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.requests import Request

from app.routes.devices import router
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
)

app = FastAPI(
    title="NetPulse",
    version="1.0.0",
    description=(
        "A layered, in-memory network device monitoring lab. "
        "No real device polling or database. Data resets on process restart."
    ),
)


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
    request: Request, error: DeviceAlreadyExistsError
) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(error)})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(
    request: Request, error: DeviceNotFoundError
) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(error)})


app.include_router(router)
