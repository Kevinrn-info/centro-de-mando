"""Contratos de sincronización con servicios externos.

La fuente de verdad SIEMPRE es la carpeta local data/. Los proveedores externos
(Google Tasks, Google Calendar, y en el futuro otros) solo reflejan esas tareas.
Agregar otro servicio = implementar estos protocolos sin tocar la API ni el frontend.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.models import Task


@runtime_checkable
class TaskSyncProvider(Protocol):
    """Servicio de listas de tareas (p. ej. Google Tasks). Para tareas SIN hora."""

    name: str

    def upsert_task(self, task: Task) -> str:
        """Crea o actualiza la tarea remota. Devuelve el id remoto."""
        ...

    def delete_task(self, remote_id: str, task_id: str) -> None:
        """Borra la tarea remota solo si pertenece a `task_id` (si no, lanza error)."""
        ...


@runtime_checkable
class CalendarSyncProvider(Protocol):
    """Servicio de calendario (p. ej. Google Calendar). Para tareas CON fecha y hora."""

    name: str

    def upsert_event(self, task: Task) -> str:
        """Crea o actualiza el evento remoto. Devuelve el id remoto."""
        ...

    def delete_event(self, remote_id: str, task_id: str) -> None:
        """Borra el evento remoto solo si pertenece a `task_id` (si no, lanza error)."""
        ...
