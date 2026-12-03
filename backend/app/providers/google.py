"""Adaptadores para Google Tasks y Google Calendar (EXPERIMENTAL, sin probar contra la API real).

Regla de mapeo:
- Tarea con `due` y `time`  -> evento en Google Calendar (duración `duration`, 60 min por defecto).
- Resto de tareas           -> Google Tasks (Google Tasks solo guarda la fecha, no la hora).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from app.models import Task
from app.providers.google_auth import build_service


def task_to_google_task(task: Task) -> dict[str, Any]:
    body: dict[str, Any] = {
        "title": task.title,
        "notes": task.body[:8000] if task.body else "",
        "status": "completed" if task.status == "done" else "needsAction",
    }
    if task.due:
        # La API exige RFC3339; la parte horaria se descarta.
        body["due"] = f"{task.due.isoformat()}T00:00:00.000Z"
    return body


def task_to_calendar_event(task: Task, tz_name: str | None = None) -> dict[str, Any]:
    if not (task.due and task.time):
        raise ValueError("Solo las tareas con fecha y hora se convierten en eventos")
    start = datetime.fromisoformat(f"{task.due.isoformat()}T{task.time}:00")
    end = start + timedelta(minutes=task.duration or 60)
    tz = tz_name or datetime.now().astimezone().tzname() or "UTC"
    prefix = "✅ " if task.status == "done" else ""
    return {
        "summary": prefix + task.title,
        "description": task.body[:8000],
        "start": {"dateTime": start.isoformat(), "timeZone": tz},
        "end": {"dateTime": end.isoformat(), "timeZone": tz},
        "extendedProperties": {"private": {"cdm_id": task.id}},
    }


class GoogleTasksProvider:
    name = "google-tasks"

    def __init__(self, token_file: Path, tasklist_id: str = "@default"):
        self._svc = build_service("tasks", "v1", token_file)
        self._list = tasklist_id

    def upsert_task(self, task: Task) -> str:
        body = task_to_google_task(task)
        api = self._svc.tasks()
        if task.google_task_id:
            res = api.patch(tasklist=self._list, task=task.google_task_id, body=body).execute()
        else:
            res = api.insert(tasklist=self._list, body=body).execute()
        return res["id"]

    def delete_task(self, remote_id: str) -> None:
        self._svc.tasks().delete(tasklist=self._list, task=remote_id).execute()


class GoogleCalendarProvider:
    name = "google-calendar"

    def __init__(self, token_file: Path, calendar_id: str = "primary", tz_name: str | None = None):
        self._svc = build_service("calendar", "v3", token_file)
        self._cal = calendar_id
        self._tz = tz_name

    def upsert_event(self, task: Task) -> str:
        body = task_to_calendar_event(task, self._tz)
        api = self._svc.events()
        if task.google_event_id:
            res = api.patch(calendarId=self._cal, eventId=task.google_event_id, body=body).execute()
        else:
            res = api.insert(calendarId=self._cal, body=body).execute()
        return res["id"]

    def delete_event(self, remote_id: str) -> None:
        self._svc.events().delete(calendarId=self._cal, eventId=remote_id).execute()
