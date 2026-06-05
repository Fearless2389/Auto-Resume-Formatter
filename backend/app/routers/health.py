from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from app.config import get_settings
from app.db import DbSession
from app.services import startup_recovery

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("")
async def healthcheck() -> dict[str, str]:
    return {"status": "ok", "app": get_settings().app_name}


@router.get("/db")
async def db_health(db: DbSession) -> dict[str, str]:
    await db.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/recovery")
async def recovery_summary() -> dict[str, int]:
    return startup_recovery.last_summary()
