"""Punto de entrada de la API.  Desarrollo:  uvicorn app.main:app --reload --host 127.0.0.1"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.routes import router
from app.config import Settings, get_settings
from app.models import Note, Task
from app.security import SecurityMiddleware
from app.services.watcher import ChangeBroadcaster, watch_data_dir
from app.storage import MarkdownStore, Repository

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    data_dir = settings.data_dir
    (data_dir / "reports").mkdir(parents=True, exist_ok=True)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        stop = asyncio.Event()
        watcher = asyncio.create_task(
            watch_data_dir(data_dir, app.state.broadcaster, stop, settings.watch_force_polling)
        )
        try:
            yield
        finally:
            stop.set()
            watcher.cancel()

    app = FastAPI(
        title="Centro de Mando",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = settings
    app.state.broadcaster = ChangeBroadcaster()
    app.state.tasks = Repository(MarkdownStore(data_dir / "tasks"), Task)
    app.state.notes = Repository(MarkdownStore(data_dir / "notes"), Note)

    # El orden importa: el último añadido es el más externo.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(SecurityMiddleware, allowed_origins=settings.allowed_origins)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts + ["testserver"])

    app.include_router(router)
    return app


app = create_app()
