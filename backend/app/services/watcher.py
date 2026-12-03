"""Vigila la carpeta data/ y notifica cambios a los clientes conectados (Server-Sent Events).

Así, si Claude, otro editor o tú mismo modifican un archivo en data/tasks, la web se
actualiza sola.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from watchfiles import awatch

log = logging.getLogger(__name__)

WATCHED_KINDS = {"tasks", "notes", "reports"}


class ChangeBroadcaster:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(queue)

    def publish(self, event: dict[str, Any]) -> None:
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                pass  # cliente lento: recargará al reconectar

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)


def kinds_from_paths(root: Path, paths: list[str]) -> set[str]:
    kinds: set[str] = set()
    for raw in paths:
        try:
            rel = Path(raw).resolve().relative_to(root)
        except ValueError:
            continue
        if rel.suffix == ".md" and rel.parts and rel.parts[0] in WATCHED_KINDS:
            kinds.add(rel.parts[0])
    return kinds


@dataclass
class WatcherStatus:
    """Estado del vigilante, expuesto en /api/health para detectar que dejó de funcionar."""

    alive: bool = False
    restarts: int = 0


async def watch_data_dir(
    root: Path,
    broadcaster: ChangeBroadcaster,
    stop_event: asyncio.Event,
    force_polling: bool = False,
    status: WatcherStatus | None = None,
    backoff: tuple[float, float] = (1.0, 30.0),
) -> None:
    """Vigila `root` hasta que `stop_event` se active; si falla, reintenta con espera creciente."""
    root = root.resolve()
    status = status if status is not None else WatcherStatus()
    delay = backoff[0]
    log.info("Vigilando cambios en %s (polling=%s)", root, force_polling)
    while not stop_event.is_set():
        try:
            status.alive = True
            async for changes in awatch(
                root, stop_event=stop_event, force_polling=force_polling, debounce=300
            ):
                delay = backoff[0]  # funciona: se reinicia la espera
                kinds = kinds_from_paths(root, [path for _, path in changes])
                if kinds:
                    broadcaster.publish(
                        {"kinds": sorted(kinds), "at": datetime.now().astimezone().isoformat()}
                    )
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - el vigilante nunca debe tumbar la API
            log.exception("El vigilante de archivos falló; reintento en %.0f s", delay)
        finally:
            status.alive = False
        if stop_event.is_set():
            break
        status.restarts += 1
        try:  # espera interrumpible por el apagado
            await asyncio.wait_for(stop_event.wait(), timeout=delay)
        except TimeoutError:
            pass
        delay = min(delay * 2, backoff[1])
