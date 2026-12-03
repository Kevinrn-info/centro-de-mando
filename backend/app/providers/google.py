"""Adaptadores para Google Tasks y Google Calendar (EXPERIMENTAL, sin probar contra la API real).

Regla de mapeo:
- Tarea con `due` y `time`  -> evento en Google Calendar (duración `duration`, 60 min por defecto).
- Resto de tareas           -> Google Tasks (Google Tasks solo guarda la fecha, no la hora).
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from app.models import Task
from app.providers.google_auth import OwnerPolicy, build_service


class ForeignRemoteError(RuntimeError):
    """El id remoto guardado en el frontmatter no pertenece a esa tarea: no se toca el remoto."""


def task_marker(task_id: str) -> str:
    """Marca al final de `notes` de Google Tasks que liga la tarea remota con la local."""
    return f"[cdm:{task_id}]"


def task_to_google_task(task: Task) -> dict[str, Any]:
    notes = f"{task.body[:7900]}\n\n" if task.body else ""
    body: dict[str, Any] = {
        "title": task.title,
        "notes": notes + task_marker(task.id),
        "status": "completed" if task.status == "done" else "needsAction",
    }
    if task.due:
        # La API exige RFC3339; la parte horaria se descarta.
        body["due"] = f"{task.due.isoformat()}T00:00:00.000Z"
    return body


def http_status(exc: Exception) -> int | None:
    """Código HTTP de un error de la API de Google (HttpError) sin importar la librería."""
    raw = getattr(getattr(exc, "resp", None), "status", None) or getattr(exc, "status_code", None)
    try:
        return int(raw) if raw is not None else None
    except (TypeError, ValueError):
        return None


def event_id_for(task_id: str) -> str:
    """Id de evento determinista (Google admite 0-9 y a-v, 5-1024 caracteres): evita duplicados."""
    return "cdm" + hashlib.sha1(task_id.encode("utf-8"), usedforsecurity=False).hexdigest()


def task_to_calendar_event(task: Task, tz_name: str | None = None) -> dict[str, Any]:
    """Con `tz_name` (IANA) el evento lleva esa zona; sin ella, el desfase horario local explícito."""
    if not (task.due and task.time):
        raise ValueError("Solo las tareas con fecha y hora se convierten en eventos")
    start = datetime.fromisoformat(f"{task.due.isoformat()}T{task.time}:00")
    if tz_name:
        start = start.replace(tzinfo=ZoneInfo(tz_name))
    else:
        start = start.astimezone()  # hora local del sistema con su desfase
    end = start + timedelta(minutes=task.duration or 60)
    prefix = "✅ " if task.status == "done" else ""
    event: dict[str, Any] = {
        "summary": prefix + task.title,
        "description": task.body[:8000],
        "start": {"dateTime": start.isoformat()},
        "end": {"dateTime": end.isoformat()},
        "extendedProperties": {"private": {"cdm_id": task.id}},
    }
    if tz_name:
        event["start"]["timeZone"] = tz_name
        event["end"]["timeZone"] = tz_name
    return event


class GoogleTasksProvider:
    name = "google-tasks"

    def __init__(self, token_file: Path, tasklist_id: str = "@default", policy: OwnerPolicy | None = None):
        self._svc = build_service("tasks", "v1", token_file, policy)
        self._list = tasklist_id

    def _check_owned(self, remote_id: str, task_id: str) -> None:
        """Solo se toca una tarea remota creada por nosotros para ESTA tarea (marca `[cdm:<id>]`)."""
        remote = self._svc.tasks().get(tasklist=self._list, task=remote_id).execute()
        if not str(remote.get("notes") or "").rstrip().endswith(task_marker(task_id)):
            raise ForeignRemoteError("La tarea remota no corresponde a esta tarea")

    def upsert_task(self, task: Task) -> str:
        body = task_to_google_task(task)
        api = self._svc.tasks()
        if task.google_task_id:
            try:
                self._check_owned(task.google_task_id, task.id)
                res = api.patch(tasklist=self._list, task=task.google_task_id, body=body).execute()
                return res["id"]
            except Exception as exc:  # noqa: BLE001
                if http_status(exc) not in (404, 410):
                    raise
                # La tarea se borró en Google: se vuelve a crear.
        return api.insert(tasklist=self._list, body=body).execute()["id"]

    def delete_task(self, remote_id: str, task_id: str) -> None:
        try:
            self._check_owned(remote_id, task_id)
            self._svc.tasks().delete(tasklist=self._list, task=remote_id).execute()
        except Exception as exc:  # noqa: BLE001
            if http_status(exc) not in (404, 410):  # ya no existía: objetivo cumplido
                raise


class GoogleCalendarProvider:
    name = "google-calendar"

    def __init__(
        self,
        token_file: Path,
        calendar_id: str = "primary",
        tz_name: str | None = None,
        policy: OwnerPolicy | None = None,
    ):
        self._svc = build_service("calendar", "v3", token_file, policy)
        self._cal = calendar_id
        self._tz = tz_name

    def _check_owned(self, remote_id: str, task_id: str) -> None:
        """Id determinista de esta tarea, o evento con `cdm_id` == id de la tarea (eventos antiguos)."""
        if remote_id == event_id_for(task_id):
            return
        event = self._svc.events().get(calendarId=self._cal, eventId=remote_id).execute()
        private = (event.get("extendedProperties") or {}).get("private") or {}
        if private.get("cdm_id") != task_id:
            raise ForeignRemoteError("El evento remoto no corresponde a esta tarea")

    def upsert_event(self, task: Task) -> str:
        body = task_to_calendar_event(task, self._tz)
        api = self._svc.events()
        if task.google_event_id:
            try:
                self._check_owned(task.google_event_id, task.id)
                res = api.patch(calendarId=self._cal, eventId=task.google_event_id, body=body).execute()
                return res["id"]
            except Exception as exc:  # noqa: BLE001
                if http_status(exc) not in (404, 410):
                    raise
                # El evento se borró en Google: se vuelve a crear con el id determinista.
        event_id = event_id_for(task.id)
        try:
            return api.insert(calendarId=self._cal, body={**body, "id": event_id}).execute()["id"]
        except Exception as exc:  # noqa: BLE001
            if http_status(exc) != 409:
                raise
            # El id ya existe (una sincronización anterior no llegó a guardarlo, o está cancelado):
            # se actualiza y se confirma en lugar de duplicar.
            patch = {**body, "status": "confirmed"}
            return api.patch(calendarId=self._cal, eventId=event_id, body=patch).execute()["id"]

    def delete_event(self, remote_id: str, task_id: str) -> None:
        try:
            self._check_owned(remote_id, task_id)
            self._svc.events().delete(calendarId=self._cal, eventId=remote_id).execute()
        except Exception as exc:  # noqa: BLE001
            if http_status(exc) not in (404, 410):
                raise
