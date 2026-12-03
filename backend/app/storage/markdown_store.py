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
- YAML se lee solo con un loader derivado de `SafeLoader` que además rechaza alias
  (sin «billion laughs»), y los archivos de más de 1 MB se rechazan.
- Las escrituras son atómicas (archivo temporal + os.replace) y los archivos nuevos se crean
  de forma exclusiva (O_EXCL).
- Borrar mueve el archivo a `data/.trash/` en vez de eliminarlo.
"""

from __future__ import annotations

import logging
import os
import re
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Generic, TypeVar

import yaml
from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)

ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,119}$")
_FRONTMATTER_RE = re.compile(r"^---[ \t]*\r?\n(?:(.*?)\r?\n)?---[ \t]*(?:\r?\n|$)", re.DOTALL)
# Un archivo de datos legítimo es pequeño (cuerpo máx. 200 000 caracteres); más es sospechoso.
MAX_FILE_BYTES = 1_048_576
# Nombres de dispositivo reservados en Windows (`con.md`, `nul.md`... no se comportan como archivos).
_RESERVED_NAMES = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {
    f"lpt{i}" for i in range(1, 10)
}


class NotFoundError(KeyError):
    pass


class InvalidIdError(ValueError):
    pass


class CorruptFileError(ValueError):
    """El archivo existe pero no se puede interpretar (YAML roto, datos inválidos, demasiado grande).

    El mensaje es genérico a propósito: no debe filtrar rutas ni contenido del archivo.
    """


class _NoAliasLoader(yaml.SafeLoader):
    """SafeLoader que rechaza anclas/alias: evita la expansión exponencial («billion laughs»)."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise yaml.YAMLError("Los alias YAML no están permitidos")
        return super().compose_node(parent, index)


class _NoAliasDumper(yaml.SafeDumper):
    """Nunca emite anclas (p. ej. `created` y `updated` comparten el mismo objeto datetime)."""

    def ignore_aliases(self, data):
        return True


def _inline_list(dumper: yaml.SafeDumper, data: list) -> yaml.Node:
    # Listas en línea (`tags: [git, infra]`), como en los archivos escritos a mano.
    return dumper.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=True)


_NoAliasDumper.add_representer(list, _inline_list)


def slugify(text: str, max_len: int = 60) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", norm.lower()).strip("-")
    return slug[:max_len].strip("-") or "item"


def parse_markdown(text: str) -> tuple[dict[str, Any], str]:
    text = text.lstrip("﻿")  # BOM, si el texto llega sin pasar por utf-8-sig
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return {}, text.strip()
    # Equivale a safe_load (solo tipos básicos) pero sin alias.
    meta = yaml.load(match.group(1) or "", Loader=_NoAliasLoader) or {}  # noqa: S506
    if not isinstance(meta, dict):
        raise ValueError("El frontmatter debe ser un mapa YAML")
    return meta, text[match.end():].strip()


def dump_markdown(meta: dict[str, Any], body: str) -> str:
    clean = {k: v for k, v in meta.items() if v is not None and v != [] and v != ""}
    front = yaml.dump(
        clean,
        Dumper=_NoAliasDumper,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,  # bloques siempre (con None, sin listas salía en una línea)
        width=1000,  # sin cortes de línea en títulos largos
    )
    body = body.strip()
    return f"---\n{front}---\n\n{body}\n" if body else f"---\n{front}---\n"


def atomic_write_text(path: Path, text: str) -> None:
    """Escribe en un temporal del mismo directorio y lo mueve con os.replace (sin dejar restos)."""
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8", newline="\n")
        for attempt in range(4):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:  # Windows: antivirus/OneDrive sujetan el archivo un instante
                if attempt == 3:
                    raise
                time.sleep(0.05 * (attempt + 1))
    finally:
        tmp.unlink(missing_ok=True)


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
        if path.stat().st_size > MAX_FILE_BYTES:
            log.warning("Archivo demasiado grande: %s", path.name)
            raise CorruptFileError("El archivo es demasiado grande")
        try:
            # utf-8-sig: tolera el BOM que añaden Notepad y otros editores de Windows.
            return parse_markdown(path.read_text(encoding="utf-8-sig"))
        except (yaml.YAMLError, ValueError) as exc:  # incluye UnicodeDecodeError
            log.warning("Archivo ilegible %s: %s", path.name, exc)
            raise CorruptFileError("El archivo está dañado o no es válido") from None

    def write(self, item_id: str, meta: dict[str, Any], body: str) -> None:
        atomic_write_text(self.path_for(item_id), dump_markdown(meta, body))

    def create_new(self, title: str, meta: dict[str, Any], body: str) -> str:
        """Crea un archivo nuevo con un id único y ya con su contenido, de forma exclusiva (O_EXCL).

        Nunca hay un archivo vacío visible y un id ocupado no se pisa, ni siquiera si otro
        proceso crea el mismo nombre a la vez.
        """
        base = slugify(title)
        if base in _RESERVED_NAMES:
            base = f"{base}-item"
        data = dump_markdown(meta, body).encode("utf-8")
        candidate, n = base, 2
        while True:
            path = self.path_for(candidate)
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            except FileExistsError:
                candidate = f"{base}-{n}"
                n += 1
                continue
            try:
                with os.fdopen(fd, "wb") as fh:
                    fh.write(data)
            except BaseException:
                path.unlink(missing_ok=True)
                raise
            return candidate

    def delete(self, item_id: str) -> None:
        path = self.path_for(item_id)
        if not path.is_file():
            raise NotFoundError(item_id)
        self.trash.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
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
        try:
            return self.model.model_validate({**meta, "id": item_id, "body": body})
        except ValidationError as exc:
            log.warning("Datos inválidos en %s.md: %s", item_id, exc)
            raise CorruptFileError("El archivo está dañado o no es válido") from None

    def list(self) -> list[M]:
        items: list[M] = []
        for item_id in self.store.ids():
            try:
                meta, body = self.store.read(item_id)
                items.append(self._to_model(item_id, meta, body))
            except (CorruptFileError, NotFoundError):  # los dañados ya se registraron al leerse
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
            item_id = self.store.create_new(payload["title"], meta, body)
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
