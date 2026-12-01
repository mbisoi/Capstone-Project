"""Run with: python -m uvicorn app.main:app --reload."""

from fastapi import FastAPI

from app.routes.devices import router

app = FastAPI(
    title="NetPulse",
    version="1.0.0",
    description=(
        "A layered, in-memory network device monitoring lab. "
        "No real device polling or database. Data resets on process restart."
    ),
)
app.include_router(router)
