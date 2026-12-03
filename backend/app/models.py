"""Modelos de dominio. Los archivos Markdown se validan contra estos modelos al leerse."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Status = Literal["todo", "doing", "done"]
Priority = Literal["low", "medium", "high"]

TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"

# Se aceptan valores en español escritos a mano en los archivos.
_STATUS_ALIASES = {
    "pendiente": "todo",
    "por hacer": "todo",
    "en progreso": "doing",
    "en_progreso": "doing",
    "en curso": "doing",
    "haciendo": "doing",
    "hecha": "done",
    "hecho": "done",
    "completada": "done",
    "terminada": "done",
}
_PRIORITY_ALIASES = {"baja": "low", "media": "medium", "normal": "medium", "alta": "high"}


def _norm_status(v: Any) -> Any:
    if isinstance(v, str):
        key = v.strip().lower()
        return _STATUS_ALIASES.get(key, key)
    return v


def _norm_priority(v: Any) -> Any:
    if isinstance(v, str):
        key = v.strip().lower()
        return _PRIORITY_ALIASES.get(key, key)
    return v


def _norm_time(v: Any) -> Any:
    """YAML 1.1 interpreta `time: 10:30` sin comillas como 630 (base 60). Lo revertimos."""
    if v is None or v == "":
        return None
    if isinstance(v, int) and not isinstance(v, bool):
        return f"{v // 60:02d}:{v % 60:02d}"
    return v


def _norm_tags(v: Any) -> Any:
    if v is None:
        return []
    if isinstance(v, str):
        return [t.strip() for t in v.split(",") if t.strip()]
    return v


class _Strict(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")


# ---------------------------------------------------------------- Tareas
class TaskCreate(_Strict):
    title: str = Field(min_length=1, max_length=200)
    status: Status = "todo"
    priority: Priority = "medium"
    project: str | None = Field(default=None, max_length=80)
    due: date | None = None
    time: str | None = Field(default=None, pattern=TIME_PATTERN)
    duration: int | None = Field(default=None, ge=5, le=24 * 60, description="Minutos")
    tags: list[str] = Field(default_factory=list, max_length=20)
    body: str = Field(default="", max_length=50_000)

    _s = field_validator("status", mode="before")(_norm_status)
    _p = field_validator("priority", mode="before")(_norm_priority)
    _t = field_validator("time", mode="before")(_norm_time)
    _g = field_validator("tags", mode="before")(_norm_tags)


class TaskUpdate(_Strict):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    status: Status | None = None
    priority: Priority | None = None
    project: str | None = Field(default=None, max_length=80)
    due: date | None = None
    time: str | None = Field(default=None, pattern=TIME_PATTERN)
    duration: int | None = Field(default=None, ge=5, le=24 * 60)
    tags: list[str] | None = Field(default=None, max_length=20)
    body: str | None = Field(default=None, max_length=50_000)

    _s = field_validator("status", mode="before")(_norm_status)
    _p = field_validator("priority", mode="before")(_norm_priority)
    _t = field_validator("time", mode="before")(_norm_time)


class Task(TaskCreate):
    id: str
    created: datetime | None = None
    updated: datetime | None = None
    google_task_id: str | None = None
    google_event_id: str | None = None


# ---------------------------------------------------------------- Notas
class NoteCreate(_Strict):
    title: str = Field(min_length=1, max_length=200)
    project: str | None = Field(default=None, max_length=80)
    tags: list[str] = Field(default_factory=list, max_length=20)
    pinned: bool = False
    body: str = Field(default="", max_length=200_000)

    _g = field_validator("tags", mode="before")(_norm_tags)


class NoteUpdate(_Strict):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    project: str | None = Field(default=None, max_length=80)
    tags: list[str] | None = Field(default=None, max_length=20)
    pinned: bool | None = None
    body: str | None = Field(default=None, max_length=200_000)


class Note(NoteCreate):
    id: str
    created: datetime | None = None
    updated: datetime | None = None


# ---------------------------------------------------------------- Otros
class ProjectSummary(BaseModel):
    name: str
    tasks_open: int
    tasks_done: int
    notes: int


class Report(BaseModel):
    date: date
    path: str
    content: str
