"""OAuth 2.0 para Google (aplicación de escritorio, flujo local).

Requiere instalar las dependencias opcionales:  pip install -r requirements-google.txt
Credenciales: secrets/google_client_secret.json (nunca en git; ver docs/integracion-google.md).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.security import write_private_file

# Permisos mínimos necesarios: solo tareas y eventos (no todo el calendario ni Gmail).
SCOPES = [
    "https://www.googleapis.com/auth/tasks",
    "https://www.googleapis.com/auth/calendar.events",
]
# Login web: identidad (correo y nombre) + los mismos permisos de sincronización, para que
# iniciar sesión deje conectado Google Tasks / Calendar de una vez.
LOGIN_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    *SCOPES,
]


class GoogleUnavailableError(RuntimeError):
    """Google no está listo. El mensaje llega a la API: nunca debe incluir rutas del servidor."""


# Clave del JSON del token donde se anota el correo dueño (quien inició sesión y puede sincronizar).
OWNER_KEY = "cdm_owner"


@dataclass(frozen=True)
class OwnerPolicy:
    """Quién puede usar el token guardado. `enforce=False`: sin login configurado, no se comprueba."""

    enforce: bool
    email: str | None = None

    def allows(self, owner: str | None) -> bool:
        if not self.enforce:
            return True
        return bool(self.email) and (owner or "").lower() == self.email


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


def _read_owner(token_file: Path) -> str | None:
    try:
        owner = json.loads(token_file.read_text("utf-8")).get(OWNER_KEY)
    except (OSError, ValueError, AttributeError):
        return None
    return owner.lower() if isinstance(owner, str) else None


def _with_owner(token_json: str, owner: str | None) -> str:
    if not owner:
        return token_json
    data = json.loads(token_json)
    data[OWNER_KEY] = owner.lower()
    return json.dumps(data)


def load_credentials(token_file: Path, policy: OwnerPolicy | None = None) -> Any:
    """Carga y refresca el token guardado. Lanza error si no existe (ejecutar `google-auth`).

    Con `policy.enforce`, el token debe pertenecer a la cuenta de sincronización (U3).
    """
    if not token_file.is_file():
        raise GoogleUnavailableError(
            "No hay token de Google. Inicia sesión con Google o ejecuta: python -m app.cli google-auth"
        )
    owner = _read_owner(token_file)
    if policy is not None and not policy.allows(owner):
        raise GoogleUnavailableError(
            "El token de Google no pertenece a la cuenta de sincronización. Vuelve a iniciar sesión "
            "con esa cuenta (CDM_GOOGLE_SYNC_EMAIL)."
        )
    _require_libraries()
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        _save_token(token_file, _with_owner(creds.to_json(), owner))
    if not creds.valid:
        raise GoogleUnavailableError("Token de Google inválido. Repite: python -m app.cli google-auth")
    return creds


def run_consent_flow(client_secret_file: Path, token_file: Path, owner: str | None = None) -> None:
    """Abre el navegador para autorizar. Solo en tu máquina (no dentro de Docker)."""
    _require_libraries()
    from google_auth_oauthlib.flow import InstalledAppFlow

    if not client_secret_file.is_file():
        raise GoogleUnavailableError("No existe el archivo de credenciales de Google (client secret)")
    flow = InstalledAppFlow.from_client_secrets_file(str(client_secret_file), SCOPES)
    creds = flow.run_local_server(host="127.0.0.1", port=0, open_browser=True)
    _save_token(token_file, _with_owner(creds.to_json(), owner))


def _save_token(token_file: Path, content: str) -> None:
    # Atómico y 0600 desde el primer byte (ver app.security.write_private_file).
    write_private_file(token_file, content)


def build_service(api: str, version: str, token_file: Path, policy: OwnerPolicy | None = None) -> Any:
    credentials = load_credentials(token_file, policy)  # antes que nada: valida dueño y librerías
    from googleapiclient.discovery import build

    return build(api, version, credentials=credentials, cache_discovery=False)


# ---------------------------------------------------------------- Login web (OAuth con redirección)
def _web_flow(client_secret_file: Path, redirect_uri: str, code_verifier: str | None = None) -> Any:
    _require_libraries()
    from google_auth_oauthlib.flow import Flow

    if not client_secret_file.is_file():
        raise GoogleUnavailableError("No existe el archivo de credenciales de Google (client secret)")
    # Google puede devolver los scopes en otro orden o con alias: no tratarlo como error.
    os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")
    return Flow.from_client_secrets_file(
        str(client_secret_file),
        scopes=LOGIN_SCOPES,
        redirect_uri=redirect_uri,
        code_verifier=code_verifier,
        autogenerate_code_verifier=code_verifier is None,
    )


def _has_refresh_token(token_file: Path) -> bool:
    try:
        return bool(json.loads(token_file.read_text("utf-8")).get("refresh_token"))
    except (OSError, ValueError):
        return False


def start_login(client_secret_file: Path, token_file: Path, redirect_uri: str) -> tuple[str, str, str]:
    """Devuelve (url de Google, state, code_verifier) para iniciar el login."""
    flow = _web_flow(client_secret_file, redirect_uri)
    url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        # Pedimos consentimiento solo si aún no hay refresh token guardado para la sincronización.
        prompt="select_account" if _has_refresh_token(token_file) else "consent",
    )
    return url, state, flow.code_verifier


def finish_login(
    client_secret_file: Path, redirect_uri: str, code: str, code_verifier: str
) -> tuple[dict[str, Any], str]:
    """Canjea el código y verifica la identidad.

    Devuelve las claims verificadas del id_token (email, email_verified, name...) y el token en
    JSON, que solo se guarda (`store_token`) tras comprobar que el correo está autorizado.
    """
    from google.auth.transport.requests import Request
    from google.oauth2 import id_token

    flow = _web_flow(client_secret_file, redirect_uri, code_verifier)
    flow.fetch_token(code=code)
    creds = flow.credentials
    claims = id_token.verify_oauth2_token(creds.id_token, Request(), audience=flow.client_config["client_id"])

    return claims, creds.to_json()


def store_token(token_file: Path, token_json: str, owner: str | None = None) -> None:
    data = json.loads(token_json)
    if owner:
        data[OWNER_KEY] = owner.lower()
    if not data.get("refresh_token") and token_file.is_file():
        # Google solo envía el refresh token la primera vez: conservamos el anterior.
        try:
            previous = json.loads(token_file.read_text("utf-8"))
            # Nunca se hereda el refresh token de otra cuenta.
            if not owner or previous.get(OWNER_KEY) in (None, owner.lower()):
                data["refresh_token"] = previous.get("refresh_token")
        except (OSError, ValueError, AttributeError):
            pass
    _save_token(token_file, json.dumps(data))
