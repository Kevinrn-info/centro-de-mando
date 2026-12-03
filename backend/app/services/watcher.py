"""Vigila la carpeta data/ y notifica cambios a los clientes conectados (Server-Sent Events).

Así, si Claude, otro editor o tú mismo modifican un archivo en data/tasks, la web se
actualiza sola.
"""

from __future__ import annotations

import asyncio
import logging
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


async def watch_data_dir(
    root: Path,
    broadcaster: ChangeBroadcaster,
    stop_event: asyncio.Event,
    force_polling: bool = False,
) -> None:
    root = root.resolve()
    log.info("Vigilando cambios en %s (polling=%s)", root, force_polling)
    try:
        async for changes in awatch(
            root, stop_event=stop_event, force_polling=force_polling, debounce=300
        ):
            kinds = kinds_from_paths(root, [path for _, path in changes])
            if kinds:
                broadcaster.publish(
                    {"kinds": sorted(kinds), "at": datetime.now().astimezone().isoformat()}
                )
    except Exception:  # noqa: BLE001 - el vigilante nunca debe tumbar la API
        log.exception("El vigilante de archivos se detuvo")
