"""Login con Google: /api/auth/*  (rutas públicas; el resto de la API exige sesión si
CDM_AUTH_ENABLED=true). Ver docs/adr/0002-login-con-google.md."""

from __future__ import annotations

import hmac
import logging
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool

from app.auth import OAUTH_COOKIE, OAUTH_COOKIE_MAX_AGE, SESSION_COOKIE, current_user, sign, unsign
from app.config import Settings
from app.providers import google_auth

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth")
CALLBACK_PATH = "/api/auth/google/callback"


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _base_url(request: Request) -> str:
    """URL pública de la web: la del navegador (vía proxy de Vite o nginx), no la del backend."""
    s = _settings(request)
    if s.public_url:
        return s.public_url.rstrip("/")
    # El Host lo controla el cliente: solo se usa si coincide con un origen permitido de la web
    # (TrustedHostMiddleware valida el nombre, no el puerto). Evita redirecciones a otros sitios.
    base = f"{request.url.scheme}://{request.headers.get('host', '')}".rstrip("/")
    if base not in {o.rstrip("/") for o in s.allowed_origins}:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Host no permitido: define CDM_PUBLIC_URL")
    return base


def _back_to_login(request: Request, error: str) -> RedirectResponse:
    resp = RedirectResponse(f"{_base_url(request)}/?auth_error={quote(error)}", status.HTTP_303_SEE_OTHER)
    resp.delete_cookie(OAUTH_COOKIE, path="/api/auth")
    return resp


def _google_problem(s: Settings) -> str | None:
    if not google_auth.libraries_installed():
        return "libraries"
    if not s.google_client_secret_file.is_file():
        return "client_secret"
    if not s.auth_allowed_emails:
        return "allowed_emails"
    return None


@router.get("/me")
def me(request: Request) -> dict:
    s = _settings(request)
    if not s.auth_enabled:
        return {"enabled": False, "authenticated": True, "user": None, "problem": None}
    user = current_user(request)
    return {
        "enabled": True,
        "authenticated": user is not None,
        "user": user.model_dump() if user else None,
        "problem": _google_problem(s),
    }


@router.get("/google/login")
def google_login(request: Request) -> Response:
    s = _settings(request)
    if not s.auth_enabled:
        return _back_to_login(request, "disabled")
    if problem := _google_problem(s):
        return _back_to_login(request, problem)

    redirect_uri = _base_url(request) + CALLBACK_PATH
    try:
        url, state, verifier = google_auth.start_login(
            s.google_client_secret_file, s.google_token_file, redirect_uri
        )
    except Exception:  # noqa: BLE001 - JSON de cliente inválido, etc.
        log.exception("No se pudo iniciar el login con Google")
        return _back_to_login(request, "client_secret")

    resp = RedirectResponse(url, status.HTTP_303_SEE_OTHER)
    resp.set_cookie(
        OAUTH_COOKIE,
        sign({"state": state, "cv": verifier}, request.app.state.session_key, OAUTH_COOKIE_MAX_AGE, "oauth"),
        max_age=OAUTH_COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",  # debe viajar en la redirección de vuelta desde accounts.google.com
        secure=redirect_uri.startswith("https://"),
        path="/api/auth",
    )
    return resp


@router.get("/google/callback")
async def google_callback(
    request: Request, code: str | None = None, state: str | None = None, error: str | None = None
) -> Response:
    s = _settings(request)
    if not s.auth_enabled:
        return _back_to_login(request, "disabled")
    if error:
        return _back_to_login(request, "denied")

    pending = unsign(request.cookies.get(OAUTH_COOKIE), request.app.state.session_key, "oauth")
    expected = pending.get("state") if pending else None
    if (
        not code
        or not state
        or not isinstance(expected, str)
        or not isinstance(pending.get("cv"), str)
        or not hmac.compare_digest(state.encode(), expected.encode())
    ):
        return _back_to_login(request, "state")

    redirect_uri = _base_url(request) + CALLBACK_PATH
    try:
        claims, token_json = await run_in_threadpool(
            google_auth.finish_login, s.google_client_secret_file, redirect_uri, code, pending["cv"]
        )
    except Exception:  # noqa: BLE001 - red, código caducado, id_token inválido...
        log.exception("Falló el canje del código de Google")
        return _back_to_login(request, "exchange")

    email = str(claims.get("email") or "").lower()
    if not claims.get("email_verified") or email not in s.auth_allowed_emails:
        log.warning("Login rechazado para %s", email or "(sin correo)")
        return _back_to_login(request, "not_allowed")

    # El mismo login deja autorizada la sincronización con Google Tasks / Calendar.
    try:
        google_auth.store_token(s.google_token_file, token_json)
    except OSError:
        log.exception("No se pudo guardar el token de Google")

    max_age = s.session_max_age_days * 86400
    resp = RedirectResponse(f"{_base_url(request)}/", status.HTTP_303_SEE_OTHER)
    resp.delete_cookie(OAUTH_COOKIE, path="/api/auth")
    resp.set_cookie(
        SESSION_COOKIE,
        sign({"email": email, "name": claims.get("name")}, request.app.state.session_key, max_age),
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=redirect_uri.startswith("https://"),
        path="/",
    )
    return resp


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout() -> Response:
    resp = Response(status_code=status.HTTP_204_NO_CONTENT)
    resp.delete_cookie(SESSION_COOKIE, path="/")
    return resp
