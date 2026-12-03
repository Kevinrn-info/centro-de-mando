"""Orquestación del login con Google (capa de servicios: API -> services -> providers).

Reúne las decisiones de negocio del login: qué falta configurar, quién puede entrar y, sobre todo,
la política de guardado del token de sincronización (ADR 0003, U3):

- El token de Google (que da acceso a Tasks/Calendar) solo se guarda si inicia sesión la cuenta de
  sincronización: `CDM_GOOGLE_SYNC_EMAIL` o, si no está definida y hay un único correo autorizado,
  ese correo. Con varios correos y sin `CDM_GOOGLE_SYNC_EMAIL` no se guarda nada.
- El correo dueño se anota dentro del JSON del token y se verifica al usarlo (`OwnerPolicy`).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.config import Settings
from app.providers import google_auth
from app.providers.google_auth import OwnerPolicy

log = logging.getLogger(__name__)


class LoginError(Exception):
    """El login no puede completarse. `reason` es un código estable que entiende el frontend."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class LoginResult:
    email: str
    name: str | None


def google_problem(settings: Settings) -> str | None:
    """Qué falta para poder iniciar sesión (código para el frontend) o None si todo está listo."""
    if not google_auth.libraries_installed():
        return "libraries"
    if not settings.google_client_secret_file.is_file():
        return "client_secret"
    if not settings.auth_allowed_emails:
        return "allowed_emails"
    return None


def effective_sync_email(settings: Settings) -> str | None:
    """Correo de la cuenta de sincronización, o None si no se puede decidir."""
    if settings.google_sync_email:
        return settings.google_sync_email
    if len(settings.auth_allowed_emails) == 1:
        return settings.auth_allowed_emails[0]
    return None


def sync_owner_policy(settings: Settings) -> OwnerPolicy:
    """Quién puede usar el token guardado. Sin login ni cuenta configurados no se comprueba."""
    enforce = bool(settings.auth_allowed_emails or settings.google_sync_email)
    return OwnerPolicy(enforce=enforce, email=effective_sync_email(settings))


def begin_login(settings: Settings, redirect_uri: str) -> tuple[str, str, str]:
    """(url de Google, state, code_verifier). Lanza la excepción del proveedor si falla."""
    token = settings.google_token_file
    return google_auth.start_login(settings.google_client_secret_file, token, redirect_uri)


def complete_login(settings: Settings, redirect_uri: str, code: str, code_verifier: str) -> LoginResult:
    """Canjea el código, comprueba identidad y lista de autorizados, y aplica la política del token.

    Lanza `LoginError("exchange")` si Google rechaza el código y `LoginError("not_allowed")` si el
    correo no está verificado o no está autorizado.
    """
    try:
        claims, token_json = google_auth.finish_login(
            settings.google_client_secret_file, redirect_uri, code, code_verifier
        )
    except Exception:  # noqa: BLE001 - red, código caducado, id_token inválido...
        log.exception("Falló el canje del código de Google")
        raise LoginError("exchange") from None

    email = str(claims.get("email") or "").lower()
    if not claims.get("email_verified") or email not in settings.auth_allowed_emails:
        log.warning("Login rechazado para %s", email or "(sin correo)")
        raise LoginError("not_allowed")

    _store_sync_token(settings, email, token_json)
    name = claims.get("name")
    return LoginResult(email=email, name=name if isinstance(name, str) else None)


def _store_sync_token(settings: Settings, email: str, token_json: str) -> None:
    sync_email = effective_sync_email(settings)
    if sync_email is None:
        log.warning(
            "Hay varios correos autorizados y CDM_GOOGLE_SYNC_EMAIL no está definido: "
            "no se guarda el token de Google (la sincronización queda desactivada)."
        )
        return
    if email != sync_email:
        log.info("Login de %s: el token de Google no se guarda (la cuenta de sincronización es otra)", email)
        return
    try:
        google_auth.store_token(settings.google_token_file, token_json, owner=email)
    except OSError:
        log.exception("No se pudo guardar el token de Google")
