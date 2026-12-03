"""Punto de entrada de la API (factoría; no se crea nada al importar este módulo).

Desarrollo:  uvicorn app.main:create_app --factory --reload --host 127.0.0.1
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import auth_routes
from app.api.routes import public_router, router
from app.auth import require_user, session_key
from app.config import Settings, get_settings
from app.models import Note, Task
from app.security import SecurityMiddleware
from app.services.watcher import ChangeBroadcaster, WatcherStatus, watch_data_dir
from app.storage import MarkdownStore, Repository

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    data_dir = settings.data_dir
    (data_dir / "reports").mkdir(parents=True, exist_ok=True)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        stop = app.state.stop_event
        watcher = asyncio.create_task(
            watch_data_dir(
                data_dir, app.state.broadcaster, stop, settings.watch_force_polling, app.state.watcher_status
            )
        )
        try:
            yield
        finally:
            stop.set()  # corta también los streams SSE abiertos
            watcher.cancel()

    app = FastAPI(
        title="Centro de Mando",
        version="0.1.0",
        lifespan=lifespan,
        # Con login activado no se publica el esquema de la API a quien no ha iniciado sesión.
        docs_url=None if settings.auth_enabled else "/api/docs",
        redoc_url=None,
        openapi_url=None if settings.auth_enabled else "/api/openapi.json",
    )
    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # `detail` en texto (contrato de errores): campo y motivo, sin devolver el valor enviado.
        parts = []
        for err in exc.errors():
            loc = ".".join(str(x) for x in err.get("loc", ()) if x not in ("body", "query", "path"))
            parts.append(f"{loc}: {err.get('msg', 'no válido')}" if loc else str(err.get("msg", "no válido")))
        return JSONResponse({"detail": "Datos no válidos. " + "; ".join(parts)}, status_code=422)

    app.state.settings = settings
    app.state.broadcaster = ChangeBroadcaster()
    app.state.watcher_status = WatcherStatus()
    app.state.stop_event = asyncio.Event()
    app.state.tasks = Repository(MarkdownStore(data_dir / "tasks"), Task)
    app.state.notes = Repository(MarkdownStore(data_dir / "notes"), Note)
    # Solo se crea/lee la clave de sesión si el login está activado.
    app.state.session_key = session_key(settings) if settings.auth_enabled else b""

    # El orden importa: el último añadido es el más externo.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(SecurityMiddleware, allowed_origins=settings.allowed_origins)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

    app.include_router(public_router)
    app.include_router(auth_routes.router)
    app.include_router(router, dependencies=[Depends(require_user)])
    return app
