"""Almacenamiento en archivos Markdown con frontmatter YAML.

Cada elemento es un archivo `<id>.md`:

    ---
    title: Configurar repositorio
    status: todo
    due: 2026-12-05
    ---

    Descripción libre en Markdown.

Decisiones de seguridad:
- Los ids se validan con una expresión estricta y la ruta resuelta debe quedar dentro
  de la carpeta (sin path traversal).
- YAML se lee siempre con `safe_load`.
- Las escrituras son atómicas (archivo temporal + os.replace).
- Borrar mueve el archivo a `data/.trash/` en vez de eliminarlo.
"""

from __future__ import annotations

import logging
import os
import re
import threading
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Generic, TypeVar

import yaml
from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)

ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,119}$")
_FRONTMATTER_RE = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", re.DOTALL)


class NotFoundError(KeyError):
    pass


class InvalidIdError(ValueError):
    pass


def slugify(text: str, max_len: int = 60) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", norm.lower()).strip("-")
    return slug[:max_len].strip("-") or "item"


def parse_markdown(text: str) -> tuple[dict[str, Any], str]:
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return {}, text.strip()
    meta = yaml.safe_load(match.group(1)) or {}
    if not isinstance(meta, dict):
        raise ValueError("El frontmatter debe ser un mapa YAML")
    return meta, text[match.end():].strip()


def dump_markdown(meta: dict[str, Any], body: str) -> str:
    clean = {k: v for k, v in meta.items() if v is not None and v != [] and v != ""}
    front = yaml.safe_dump(clean, allow_unicode=True, sort_keys=False, default_flow_style=None)
    body = body.strip()
    return f"---\n{front}---\n\n{body}\n" if body else f"---\n{front}---\n"


class MarkdownStore:
    """Operaciones de bajo nivel sobre una carpeta de archivos .md."""

    def __init__(self, directory: Path):
        self.dir = directory.resolve()
        self.dir.mkdir(parents=True, exist_ok=True)
        self.trash = self.dir.parent / ".trash" / self.dir.name
        self._lock = threading.Lock()

    def path_for(self, item_id: str) -> Path:
        if not isinstance(item_id, str) or not ID_RE.fullmatch(item_id):
            raise InvalidIdError(item_id)
        path = (self.dir / f"{item_id}.md").resolve()
        if path.parent != self.dir:
            raise InvalidIdError(item_id)
        return path

    def ids(self) -> list[str]:
        result = []
        for p in sorted(self.dir.glob("*.md")):
            if ID_RE.fullmatch(p.stem):
                result.append(p.stem)
            else:
                log.warning("Ignorado %s: el nombre debe ser minúsculas, números y guiones", p.name)
        return result

    def read(self, item_id: str) -> tuple[dict[str, Any], str]:
        path = self.path_for(item_id)
        if not path.is_file():
            raise NotFoundError(item_id)
        return parse_markdown(path.read_text(encoding="utf-8"))

    def write(self, item_id: str, meta: dict[str, Any], body: str) -> None:
        path = self.path_for(item_id)
        tmp = path.with_name(f".{path.name}.tmp")
        tmp.write_text(dump_markdown(meta, body), encoding="utf-8", newline="\n")
        os.replace(tmp, path)

    def allocate_id(self, title: str) -> str:
        """Reserva un id único creando el archivo vacío (llamar con el lock tomado)."""
        base = slugify(title)
        candidate, n = base, 2
        while self.path_for(candidate).exists():
            candidate = f"{base}-{n}"
            n += 1
        self.path_for(candidate).touch()
        return candidate

    def delete(self, item_id: str) -> None:
        path = self.path_for(item_id)
        if not path.is_file():
            raise NotFoundError(item_id)
        self.trash.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        os.replace(path, self.trash / f"{item_id}.{stamp}.md")

    @property
    def lock(self) -> threading.Lock:
        return self._lock


M = TypeVar("M", bound=BaseModel)


def _now() -> datetime:
    return datetime.now().astimezone().replace(microsecond=0)


class Repository(Generic[M]):
    """Convierte archivos <-> modelos validados. `body` es el contenido Markdown."""

    def __init__(self, store: MarkdownStore, model: type[M]):
        self.store = store
        self.model = model

    def _to_model(self, item_id: str, meta: dict[str, Any], body: str) -> M:
        meta = dict(meta)
        meta.setdefault("title", item_id.replace("-", " ").capitalize())
        return self.model.model_validate({**meta, "id": item_id, "body": body})

    def list(self) -> list[M]:
        items: list[M] = []
        for item_id in self.store.ids():
            try:
                meta, body = self.store.read(item_id)
                items.append(self._to_model(item_id, meta, body))
            except (ValidationError, ValueError, yaml.YAMLError) as exc:
                log.warning("Archivo inválido %s.md: %s", item_id, exc)
            except NotFoundError:
                continue
        return items

    def get(self, item_id: str) -> M:
        meta, body = self.store.read(item_id)
        return self._to_model(item_id, meta, body)

    def create(self, data: BaseModel) -> M:
        payload = data.model_dump(mode="python")
        body = payload.pop("body", "") or ""
        now = _now()
        meta = {**payload, "created": now, "updated": now}
        with self.store.lock:
            item_id = self.store.allocate_id(payload["title"])
            self.store.write(item_id, meta, body)
        return self.get(item_id)

    def update(self, item_id: str, patch: BaseModel) -> M:
        changes = patch.model_dump(mode="python", exclude_unset=True)
        with self.store.lock:
            meta, body = self.store.read(item_id)
            if "body" in changes:
                body = changes.pop("body") or ""
            meta.update(changes)
            meta["updated"] = _now()
            # Validar antes de escribir para no guardar datos inválidos.
            self._to_model(item_id, meta, body)
            self.store.write(item_id, meta, body)
        return self.get(item_id)

    def set_fields(self, item_id: str, **fields: Any) -> None:
        """Actualiza metadatos internos (p. ej. ids de Google) sin tocar `updated`."""
        with self.store.lock:
            meta, body = self.store.read(item_id)
            meta.update(fields)
            self.store.write(item_id, meta, body)

    def delete(self, item_id: str) -> None:
        with self.store.lock:
            self.store.delete(item_id)
