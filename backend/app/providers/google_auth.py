"""OAuth 2.0 para Google (aplicación de escritorio, flujo local).

Requiere instalar las dependencias opcionales:  pip install -r requirements-google.txt
Credenciales: secrets/google_client_secret.json (nunca en git; ver docs/integracion-google.md).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

# Permisos mínimos necesarios: solo tareas y eventos (no todo el calendario ni Gmail).
SCOPES = [
    "https://www.googleapis.com/auth/tasks",
    "https://www.googleapis.com/auth/calendar.events",
]


class GoogleUnavailableError(RuntimeError):
    pass


def libraries_installed() -> bool:
    try:
        import google.oauth2.credentials  # noqa: F401
        import googleapiclient.discovery  # noqa: F401
    except ImportError:
        return False
    return True


def _require_libraries() -> None:
    if not libraries_installed():
        raise GoogleUnavailableError(
            "Faltan librerías de Google. Ejecuta: pip install -r requirements-google.txt"
        )


def load_credentials(token_file: Path) -> Any:
    """Carga y refresca el token guardado. Lanza error si no existe (ejecutar `google-auth`)."""
    _require_libraries()
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    if not token_file.is_file():
        raise GoogleUnavailableError(
            "No hay token de Google. Ejecuta: python -m app.cli google-auth"
        )
    creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save_token(token_file, creds.to_json())
    if not creds.valid:
        raise GoogleUnavailableError("Token de Google inválido. Repite: python -m app.cli google-auth")
    return creds


def run_consent_flow(client_secret_file: Path, token_file: Path) -> None:
    """Abre el navegador para autorizar. Solo en tu máquina (no dentro de Docker)."""
    _require_libraries()
    from google_auth_oauthlib.flow import InstalledAppFlow

    if not client_secret_file.is_file():
        raise GoogleUnavailableError(f"No existe {client_secret_file}")
    flow = InstalledAppFlow.from_client_secrets_file(str(client_secret_file), SCOPES)
    creds = flow.run_local_server(host="127.0.0.1", port=0, open_browser=True)
    _save_token(token_file, creds.to_json())


def _save_token(token_file: Path, content: str) -> None:
    token_file.parent.mkdir(parents=True, exist_ok=True)
    token_file.write_text(content, encoding="utf-8")
    try:
        os.chmod(token_file, 0o600)  # sin efecto real en Windows, útil en Linux/Docker
    except OSError:
        pass


def build_service(api: str, version: str, token_file: Path) -> Any:
    from googleapiclient.discovery import build

    return build(api, version, credentials=load_credentials(token_file), cache_discovery=False)
