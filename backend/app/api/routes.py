"""Endpoints REST + stream de eventos. Todo bajo /api.

`router` exige sesión cuando el login está activado (ver main.py); `public_router` no."""

from __future__ import annotations

import asyncio
import json
from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app.models import (
    Note,
    NoteCreate,
    NoteUpdate,
    ProjectSummary,
    Report,
    Task,
    TaskCreate,
    TaskUpdate,
)
from app.providers.google_auth import libraries_installed
from app.services.reports import report_path, write_daily_report
from app.storage import CorruptFileError, InvalidIdError, NotFoundError, Repository

router = APIRouter(prefix="/api")
public_router = APIRouter(prefix="/api")


def _tasks(request: Request) -> Repository[Task]:
    return request.app.state.tasks


def _notes(request: Request) -> Repository[Note]:
    return request.app.state.notes


def _guard(fn, *args):
    try:
        return fn(*args)
    except InvalidIdError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Id inválido") from None
    except NotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No encontrado") from None
    except CorruptFileError as exc:
        # Mensaje genérico del almacén: sin rutas ni contenido del archivo.
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None


# ---------------------------------------------------------------- Salud
@public_router.get("/health")
def health(request: Request) -> dict:
    return {"status": "ok", "listeners": request.app.state.broadcaster.subscriber_count}


# ---------------------------------------------------------------- Tareas
@router.get("/tasks", response_model=list[Task])
def list_tasks(
    request: Request,
    project: str | None = None,
    task_status: str | None = Query(default=None, alias="status"),
    date_from: date | None = Query(default=None, alias="from"),
    date_to: date | None = Query(default=None, alias="to"),
) -> list[Task]:
    items = _tasks(request).list()
    if project:
        items = [t for t in items if t.project == project]
    if task_status:
        items = [t for t in items if t.status == task_status]
    if date_from:
        items = [t for t in items if t.due and t.due >= date_from]
    if date_to:
        items = [t for t in items if t.due and t.due <= date_to]
    return items


@router.post("/tasks", response_model=Task, status_code=status.HTTP_201_CREATED)
def create_task(request: Request, data: TaskCreate) -> Task:
    return _tasks(request).create(data)


@router.get("/tasks/{task_id}", response_model=Task)
def get_task(request: Request, task_id: str) -> Task:
    return _guard(_tasks(request).get, task_id)


@router.patch("/tasks/{task_id}", response_model=Task)
def update_task(request: Request, task_id: str, patch: TaskUpdate) -> Task:
    return _guard(_tasks(request).update, task_id, patch)


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(request: Request, task_id: str) -> Response:
    _guard(_tasks(request).delete, task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------- Notas
@router.get("/notes", response_model=list[Note])
def list_notes(request: Request, project: str | None = None) -> list[Note]:
    items = _notes(request).list()
    if project:
        items = [n for n in items if n.project == project]
    return items


@router.post("/notes", response_model=Note, status_code=status.HTTP_201_CREATED)
def create_note(request: Request, data: NoteCreate) -> Note:
    return _notes(request).create(data)


@router.get("/notes/{note_id}", response_model=Note)
def get_note(request: Request, note_id: str) -> Note:
    return _guard(_notes(request).get, note_id)


@router.patch("/notes/{note_id}", response_model=Note)
def update_note(request: Request, note_id: str, patch: NoteUpdate) -> Note:
    return _guard(_notes(request).update, note_id, patch)


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(request: Request, note_id: str) -> Response:
    _guard(_notes(request).delete, note_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------- Proyectos
@router.get("/projects", response_model=list[ProjectSummary])
def list_projects(request: Request) -> list[ProjectSummary]:
    summary: dict[str, ProjectSummary] = {}

    def row(name: str) -> ProjectSummary:
        return summary.setdefault(name, ProjectSummary(name=name, tasks_open=0, tasks_done=0, notes=0))

    for t in _tasks(request).list():
        if t.project:
            r = row(t.project)
            if t.status == "done":
                r.tasks_done += 1
            else:
                r.tasks_open += 1
    for n in _notes(request).list():
        if n.project:
            row(n.project).notes += 1
    return sorted(summary.values(), key=lambda p: p.name.lower())


# ---------------------------------------------------------------- Reportes
@router.get("/reports", response_model=list[str])
def list_reports(request: Request) -> list[str]:
    reports_dir = request.app.state.settings.data_dir / "reports"
    return sorted((p.stem for p in reports_dir.glob("????-??-??.md")), reverse=True)


@router.get("/reports/{day}", response_model=Report)
def get_report(request: Request, day: date) -> Report:
    path = report_path(request.app.state.settings.data_dir / "reports", day)
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Reporte no encontrado")
    return Report(date=day, path=f"data/reports/{path.name}", content=path.read_text("utf-8"))


@router.post("/reports/daily", response_model=Report, status_code=status.HTTP_201_CREATED)
def generate_daily_report(request: Request, day: date | None = None) -> Report:
    day = day or date.today()
    path = write_daily_report(
        _tasks(request).list(), request.app.state.settings.data_dir / "reports", day
    )
    return Report(date=day, path=f"data/reports/{path.name}", content=path.read_text("utf-8"))


# ---------------------------------------------------------------- Integraciones
@router.get("/integrations")
def integrations(request: Request) -> dict:
    s = request.app.state.settings
    return {
        "google": {
            "enabled": s.google_enabled,
            "libraries": libraries_installed(),
            "client_secret": s.google_client_secret_file.is_file(),
            "authorized": s.google_token_file.is_file(),
        }
    }


@router.post("/integrations/google/sync")
async def google_sync(request: Request) -> dict:
    s = request.app.state.settings
    if not s.google_enabled:
        raise HTTPException(status.HTTP_409_CONFLICT, "Integración con Google desactivada")
    from app.providers.google_auth import GoogleUnavailableError
    from app.services.sync import build_google_providers, push_all

    try:
        tasks_p, cal_p = await run_in_threadpool(build_google_providers, s)
    except GoogleUnavailableError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    result = await run_in_threadpool(push_all, _tasks(request), tasks_p, cal_p)
    return result.__dict__


# ---------------------------------------------------------------- Eventos en vivo (SSE)
@router.get("/events")
async def events(request: Request) -> StreamingResponse:
    broadcaster = request.app.state.broadcaster
    queue = broadcaster.subscribe()

    async def stream():
        try:
            yield "retry: 3000\n\n"
            yield "event: ready\ndata: {}\n\n"
            while not await request.is_disconnected():
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                    yield f"event: change\ndata: {json.dumps(event)}\n\n"
                except TimeoutError:
                    yield ": ping\n\n"
        finally:
            broadcaster.unsubscribe(queue)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
