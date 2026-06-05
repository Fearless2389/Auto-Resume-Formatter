from __future__ import annotations

import uuid

from app.services.batch_orchestrator import run_batch


async def generate_batch(batch_id: uuid.UUID) -> None:
    await run_batch(batch_id)
