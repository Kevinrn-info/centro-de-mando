"""Sesiones de usuario para el login con Google.

La sesión es una cookie HttpOnly firmada con HMAC-SHA256 (sin dependencias extra ni base de
datos): contiene el correo, el nombre y la fecha de caducidad. Si alguien la modifica, la
firma deja de cuadrar y se rechaza.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from fastapi import HTTPException, Request, status
from pydantic import BaseModel

from app.config import MIN_SESSION_SECRET_LEN, Settings
from app.security import write_private_file

SESSION_COOKIE = "cdm_session"
OAUTH_COOKIE = "cdm_oauth"  # estado temporal del flujo OAuth (state + PKCE)
OAUTH_COOKIE_MAX_AGE = 600


class User(BaseModel):
    email: str
    name: str | None = None


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def session_key(settings: Settings) -> bytes:
    """Clave de firma: CDM_SESSION_SECRET o, si no existe, una aleatoria guardada en disco."""
    if settings.session_secret is not None:
        return settings.session_secret.get_secret_value().encode("utf-8")
    path = settings.session_secret_file
    if path.is_file():
        key = path.read_text("utf-8").strip()
        # Un archivo vacío o truncado daría una clave conocida: cualquiera podría firmar sesiones.
        if len(key) < MIN_SESSION_SECRET_LEN:
            raise RuntimeError(
                f"{path} está vacío o es demasiado corto (mínimo {MIN_SESSION_SECRET_LEN} caracteres): "
                "bórralo para regenerarlo o define CDM_SESSION_SECRET."
            )
        return key.encode("utf-8")
    key = secrets.token_urlsafe(48)
    if not write_private_file(path, key, keep_existing=True):
        # Otro proceso (CLI, --reload) la creó a la vez: se usa la suya para no invalidar sesiones.
        return session_key(settings)
    return key.encode("utf-8")


def _mac(key: bytes, purpose: str, body: str) -> str:
    # El propósito entra en la firma: un token de un tipo (p. ej. "oauth") no vale como otro ("session").
    return _b64(hmac.new(key, f"{purpose}.{body}".encode("ascii"), hashlib.sha256).digest())


def sign(payload: dict[str, Any], key: bytes, max_age: int, purpose: str = "session") -> str:
    body = _b64(json.dumps({**payload, "exp": int(time.time()) + max_age}, separators=(",", ":")).encode())
    return f"{body}.{_mac(key, purpose, body)}"


def unsign(token: str | None, key: bytes, purpose: str = "session") -> dict[str, Any] | None:
    """Devuelve el contenido si la firma y la caducidad son válidas; None ante cualquier otra cosa."""
    if not token or token.count(".") != 1 or not token.isascii():
        return None  # cookies con bytes no ASCII (otra app de localhost puede fijarlas) -> no 500
    body, mac = token.split(".")
    if not hmac.compare_digest(mac.encode("ascii"), _mac(key, purpose, body).encode("ascii")):
        return None
    try:
        data = json.loads(_unb64(body))
        if not isinstance(data, dict) or int(data.get("exp", 0)) < time.time():
            return None
    except (ValueError, TypeError):
        return None
    return data


def current_user(request: Request) -> User | None:
    settings: Settings = request.app.state.settings
    data = unsign(request.cookies.get(SESSION_COOKIE), request.app.state.session_key)
    if not data or not isinstance(data.get("email"), str):
        return None
    # Si quitan un correo de la lista, su sesión deja de valer al instante.
    if data["email"].lower() not in settings.auth_allowed_emails:
        return None
    return User(email=data["email"], name=data.get("name"))


def require_user(request: Request) -> User | None:
    """Dependencia para las rutas protegidas. Sin efecto si el login está desactivado."""
    if not request.app.state.settings.auth_enabled:
        return None
    user = current_user(request)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inicia sesión")
    return user
