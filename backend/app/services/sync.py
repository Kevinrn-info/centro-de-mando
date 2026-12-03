"""Sincronización unidireccional local -> Google (push). La carpeta data/ manda.

Garantías:
- Idempotente: los eventos usan un id determinista (derivado del id de la tarea), así que repetir
  una sincronización o recuperarse de un fallo a medias no duplica nada.
- Si el elemento remoto se borró en Google (404/410) se vuelve a crear.
- Una tarea que cambia de tipo (con hora -> sin hora o al revés) borra su elemento remoto anterior.
- Solo una sincronización a la vez (lock global); la segunda recibe `SyncBusyError`.
- Los errores se devuelven sin detalles internos (rutas, URLs); el detalle completo va al log.
"""

from __future__ import annotations

import logging
import os
import threading
from dataclasses import dataclass, field
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.config import Settings
from app.models import Task
from app.providers.base import CalendarSyncProvider, TaskSyncProvider
from app.storage import Repository

log = logging.getLogger(__name__)

_SYNC_LOCK = threading.Lock()


class SyncBusyError(RuntimeError):
    """Ya hay una sincronización en curso."""


@dataclass
class SyncResult:
    tasks_pushed: int = 0
    events_pushed: int = 0
    removed: int = 0  # elementos remotos borrados por cambio de tipo (evento <-> tarea)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    @property
    def pushed(self) -> int:
        return self.tasks_pushed + self.events_pushed

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "tasks_pushed": self.tasks_pushed,
            "events_pushed": self.events_pushed,
            "removed": self.removed,
            "errors": list(self.errors),
        }


def resolve_timezone(name: str | None) -> str | None:
    """Nombre IANA a usar en Calendar, o None si no se conoce (entonces se usa el desfase local).

    Un nombre configurado (CDM_TIMEZONE) que no existe cae a UTC con un aviso.
    """
    candidate = (name or "").strip() or os.environ.get("TZ", "").strip()
    if not candidate:
        return None
    try:
        ZoneInfo(candidate)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        if name:
            log.warning("CDM_TIMEZONE=%r no es una zona IANA válida; se usa UTC", name)
            return "UTC"
        return None
    return candidate


def build_google_providers(settings: Settings) -> tuple[TaskSyncProvider, CalendarSyncProvider]:
    from app.providers.google import GoogleCalendarProvider, GoogleTasksProvider
    from app.services.auth import sync_owner_policy

    policy = sync_owner_policy(settings)  # el token debe ser de la cuenta de sincronización
    return (
        GoogleTasksProvider(settings.google_token_file, settings.google_tasklist_id, policy),
        GoogleCalendarProvider(
            settings.google_token_file,
            settings.google_calendar_id,
            resolve_timezone(settings.timezone),
            policy,
        ),
    )


def _describe(exc: Exception) -> str:
    """Resumen seguro de un error remoto: tipo y código HTTP, nunca el mensaje completo."""
    status = getattr(getattr(exc, "resp", None), "status", None) or getattr(exc, "status_code", None)
    return f"{type(exc).__name__}" + (f" (HTTP {status})" if status else "")


def push_all(
    repo: Repository[Task], tasks_provider: TaskSyncProvider, calendar_provider: CalendarSyncProvider
) -> SyncResult:
    if not _SYNC_LOCK.acquire(blocking=False):
        raise SyncBusyError("Ya hay una sincronización en curso")
    try:
        return _push_all(repo, tasks_provider, calendar_provider)
    finally:
        _SYNC_LOCK.release()


def _push_all(
    repo: Repository[Task], tasks_provider: TaskSyncProvider, calendar_provider: CalendarSyncProvider
) -> SyncResult:
    result = SyncResult()
    for task in repo.list():
        try:
            fields: dict[str, str | None] = {}
            if task.due and task.time:
                remote = calendar_provider.upsert_event(task)
                result.events_pushed += 1
                if remote != task.google_event_id:
                    fields["google_event_id"] = remote
                if task.google_task_id:  # antes era una tarea de Google Tasks: se retira
                    tasks_provider.delete_task(task.google_task_id, task.id)
                    fields["google_task_id"] = None
                    result.removed += 1
            else:
                remote = tasks_provider.upsert_task(task)
                result.tasks_pushed += 1
                if remote != task.google_task_id:
                    fields["google_task_id"] = remote
                if task.google_event_id:  # antes era un evento de Calendar: se retira
                    calendar_provider.delete_event(task.google_event_id, task.id)
                    fields["google_event_id"] = None
                    result.removed += 1
            if fields:
                repo.set_fields(task.id, **fields)
        except Exception as exc:  # noqa: BLE001 - seguimos con las demás tareas
            log.warning("Fallo al sincronizar %s: %s", task.id, exc)
            result.errors.append(f"{task.id}: {_describe(exc)}")
    return result
