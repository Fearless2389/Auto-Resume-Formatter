from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import batches, clients, employees, generated, health, templates
from app.services import startup_recovery
from app.services.cleanup import cleanup_loop, purge_expired
import app.models  # noqa: F401 — registers models + recovery callbacks


@asynccontextmanager
async def lifespan(app: FastAPI):
    await startup_recovery.run()
    try:
        await purge_expired()
    except Exception:  # noqa: BLE001 — non-fatal at boot
        pass
    cleanup_task = asyncio.create_task(cleanup_loop())
    try:
        yield
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except (asyncio.CancelledError, Exception):  # noqa: BLE001
            pass


def create_app() -> FastAPI:
    settings = get_settings()
    settings.storage_root.mkdir(parents=True, exist_ok=True)

    app = FastAPI(
        title="Resume Formatter API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(clients.router)
    app.include_router(employees.router)
    app.include_router(templates.router)
    app.include_router(batches.router)
    app.include_router(generated.router)
    return app


app = create_app()
