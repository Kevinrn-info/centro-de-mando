"""Modelos de dominio. Los archivos Markdown se validan contra estos modelos al leerse."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Status = Literal["todo", "doing", "done"]
Priority = Literal["low", "medium", "high"]

TIME_PATTERN = r"^([01]\d|2[0-3]):[0-5]\d$"
MAX_TAG_LEN = 40
Tag = Annotated[str, Field(max_length=MAX_TAG_LEN)]  # solo en modelos de ENTRADA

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


def _norm_tags_lenient(v: Any) -> Any:
    """Lectura de archivos: acepta lista o texto separado por comas y convierte números a texto."""
    v = _norm_tags(v)
    if isinstance(v, list):
        return [str(t).strip() for t in v if t is not None and str(t).strip()]
    return v


def _to_text(v: Any) -> Any:
    return str(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v


class _Strict(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")


class _NoNulls(_Strict):
    """Modelos de PATCH: un campo que no admite vacío no puede enviarse como null (422, no 500)."""

    _not_nullable: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _reject_nulls(self):
        for name in self._not_nullable:
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"«{name}» no puede ser nulo")
        return self


# ---------------------------------------------------------------- Tareas
class TaskCreate(_Strict):
    title: str = Field(min_length=1, max_length=200)
    status: Status = "todo"
    priority: Priority = "medium"
    project: str | None = Field(default=None, max_length=80)
    due: date | None = None
    time: str | None = Field(default=None, pattern=TIME_PATTERN)
    duration: int | None = Field(default=None, ge=5, le=24 * 60, description="Minutos")
    tags: list[Tag] = Field(default_factory=list, max_length=20)
    body: str = Field(default="", max_length=50_000)

    _s = field_validator("status", mode="before")(_norm_status)
    _p = field_validator("priority", mode="before")(_norm_priority)
    _t = field_validator("time", mode="before")(_norm_time)
    _g = field_validator("tags", mode="before")(_norm_tags)


class TaskUpdate(_NoNulls):
    _not_nullable = ("title", "status", "priority")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    status: Status | None = None
    priority: Priority | None = None
    project: str | None = Field(default=None, max_length=80)
    due: date | None = None
    time: str | None = Field(default=None, pattern=TIME_PATTERN)
    duration: int | None = Field(default=None, ge=5, le=24 * 60)
    tags: list[Tag] | None = Field(default=None, max_length=20)
    body: str | None = Field(default=None, max_length=50_000)

    _s = field_validator("status", mode="before")(_norm_status)
    _p = field_validator("priority", mode="before")(_norm_priority)
    _t = field_validator("time", mode="before")(_norm_time)
    _g = field_validator("tags", mode="before")(_norm_tags)


class Task(_Strict):
    """Tarea tal como se LEE de un archivo (y se devuelve por la API).

    Sin límites de longitud/rango: los de `TaskCreate`/`TaskUpdate` protegen la entrada de la API,
    pero un archivo escrito a mano que los supere no debe desaparecer de la lista.
    """

    id: str
    title: str
    status: Status = "todo"
    priority: Priority = "medium"
    project: str | None = None
    due: date | None = None
    time: str | None = None
    duration: int | None = None
    tags: list[str] = Field(default_factory=list)
    body: str = ""
    created: datetime | None = None
    updated: datetime | None = None
    google_task_id: str | None = None
    google_event_id: str | None = None

    _s = field_validator("status", mode="before")(_norm_status)
    _p = field_validator("priority", mode="before")(_norm_priority)
    _t = field_validator("time", mode="before")(_norm_time)
    _g = field_validator("tags", mode="before")(_norm_tags_lenient)
    _x = field_validator("project", "title", mode="before")(_to_text)


# ---------------------------------------------------------------- Notas
class NoteCreate(_Strict):
    title: str = Field(min_length=1, max_length=200)
    project: str | None = Field(default=None, max_length=80)
    tags: list[Tag] = Field(default_factory=list, max_length=20)
    pinned: bool = False
    body: str = Field(default="", max_length=200_000)

    _g = field_validator("tags", mode="before")(_norm_tags)


class NoteUpdate(_NoNulls):
    _not_nullable = ("title",)

    title: str | None = Field(default=None, min_length=1, max_length=200)
    project: str | None = Field(default=None, max_length=80)
    tags: list[Tag] | None = Field(default=None, max_length=20)
    pinned: bool | None = None
    body: str | None = Field(default=None, max_length=200_000)

    _g = field_validator("tags", mode="before")(_norm_tags)


class Note(_Strict):
    """Nota tal como se LEE de un archivo (sin los límites de entrada de `NoteCreate`)."""

    id: str
    title: str
    project: str | None = None
    tags: list[str] = Field(default_factory=list)
    pinned: bool = False
    body: str = ""
    created: datetime | None = None
    updated: datetime | None = None

    _g = field_validator("tags", mode="before")(_norm_tags_lenient)
    _x = field_validator("project", "title", mode="before")(_to_text)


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
