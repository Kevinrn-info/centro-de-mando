"""Middleware de seguridad (ASGI puro, compatible con streaming).

- Rechaza peticiones que modifican datos (POST/PATCH/PUT/DELETE) si traen un `Origin`
  que no está en la lista blanca. Evita que una web maliciosa abierta en tu navegador
  modifique tus tareas a través de localhost (CSRF).
- Si no hay `Origin`, usa `Sec-Fetch-Site` (lo pone el navegador, no se puede falsificar desde
  JS): solo se aceptan `same-origin` y `none`. Sin ninguna de las dos cabeceras (curl, CLI)
  se permite: no es un navegador y no hay cookies ajenas en juego.
- Añade cabeceras de seguridad a todas las respuestas.
"""

from __future__ import annotations

import contextlib
import os
import tempfile
from pathlib import Path

from starlette.types import ASGIApp, Message, Receive, Scope, Send

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
TRUSTED_FETCH_SITES = {"same-origin", "none"}

SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"cross-origin-resource-policy", b"same-origin"),
    (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
]


class SecurityMiddleware:
    def __init__(self, app: ASGIApp, allowed_origins: list[str]):
        self.app = app
        self.allowed = {o.rstrip("/") for o in allowed_origins}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        if scope["method"] not in SAFE_METHODS:
            headers = dict(scope.get("headers") or [])
            origin = headers.get(b"origin", b"").decode("latin-1").rstrip("/")
            fetch_site = headers.get(b"sec-fetch-site", b"").decode("latin-1").lower()
            if (origin and origin not in self.allowed) or (
                not origin and fetch_site and fetch_site not in TRUSTED_FETCH_SITES
            ):
                await send({
                    "type": "http.response.start",
                    "status": 403,
                    "headers": [(b"content-type", b"application/json"), *SECURITY_HEADERS],
                })
                await send({"type": "http.response.body", "body": b'{"detail":"Origen no permitido"}'})
                return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message.setdefault("headers", [])
                message["headers"] = list(message["headers"]) + SECURITY_HEADERS
            await send(message)

        await self.app(scope, receive, send_with_headers)


def write_private_file(path: Path, content: str, *, keep_existing: bool = False) -> bool:
    """Escribe un secreto de forma atómica y legible solo por el dueño (0600 desde el primer byte).

    `mkstemp` crea el temporal con O_EXCL y modo 0600 en la misma carpeta; después se sustituye
    el destino con `os.replace` (un corte a mitad nunca deja el archivo anterior a medias).
    Con `keep_existing=True` no se pisa un archivo creado entretanto por otro proceso
    (`os.link` falla si ya existe) y se devuelve False. Devuelve True si se escribió.
    En Windows los permisos los hereda la carpeta (perfil del usuario).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        if keep_existing:
            try:
                os.link(tmp, path)
            except FileExistsError:
                return False
            except OSError:  # sistema de archivos sin enlaces duros
                if path.exists():
                    return False
                os.replace(tmp, path)
            return True
        os.replace(tmp, path)
        return True
    finally:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)
