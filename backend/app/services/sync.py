"""Sincronización unidireccional local -> Google (push). La carpeta data/ manda."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from app.config import Settings
from app.models import Task
from app.providers.base import CalendarSyncProvider, TaskSyncProvider
from app.storage import Repository

log = logging.getLogger(__name__)


@dataclass
class SyncResult:
    tasks_pushed: int = 0
    events_pushed: int = 0
    errors: list[str] = field(default_factory=list)


def build_google_providers(settings: Settings) -> tuple[TaskSyncProvider, CalendarSyncProvider]:
    from app.providers.google import GoogleCalendarProvider, GoogleTasksProvider

    return (
        GoogleTasksProvider(settings.google_token_file, settings.google_tasklist_id),
        GoogleCalendarProvider(settings.google_token_file, settings.google_calendar_id),
    )


def push_all(
    repo: Repository[Task], tasks_provider: TaskSyncProvider, calendar_provider: CalendarSyncProvider
) -> SyncResult:
    result = SyncResult()
    for task in repo.list():
        try:
            if task.due and task.time:
                remote = calendar_provider.upsert_event(task)
                if remote != task.google_event_id:
                    repo.set_fields(task.id, google_event_id=remote)
                result.events_pushed += 1
            else:
                remote = tasks_provider.upsert_task(task)
                if remote != task.google_task_id:
                    repo.set_fields(task.id, google_task_id=remote)
                result.tasks_pushed += 1
        except Exception as exc:  # noqa: BLE001 - seguimos con las demás tareas
            log.warning("Fallo al sincronizar %s: %s", task.id, exc)
            result.errors.append(f"{task.id}: {exc}")
    return result
