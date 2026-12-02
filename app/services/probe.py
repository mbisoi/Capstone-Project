"""Safe asynchronous simulation of a device check."""

import asyncio

from app.models import ProbeResponse


async def simulate_device_probe(device_id: str) -> ProbeResponse:
    await asyncio.sleep(0.2)
    return ProbeResponse(device_id=device_id, reachable=True, simulated=True)
