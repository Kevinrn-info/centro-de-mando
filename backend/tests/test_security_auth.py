"""Regresiones de la revisión de seguridad del login con Google (ver docs/seguridad.md)."""

import os
import stat

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import auth as auth_module
from app.auth import OAUTH_COOKIE, SESSION_COOKIE, session_key, sign, unsign
from app.config import Settings
from app.main import create_app
from app.providers import google_auth

ORIGIN = {"Origin": "http://localhost:5173"}
SECRET = "clave-de-prueba-suficientemente-larga"


@pytest.fixture
def auth_settings(tmp_path):
    client_secret = tmp_path / "secrets" / "client.json"
    client_secret.parent.mkdir()
    client_secret.write_text("{}", encoding="utf-8")
    return Settings(
        data_dir=tmp_path / "data",
        auth_enabled=True,
        auth_allowed_emails=["yo@example.com"],
        session_secret=SECRET,
        google_client_secret_file=client_secret,
        google_token_file=tmp_path / "secrets" / "token.json",
        # TestClient usa Host "testserver": se declara como host y origen web de prueba.
        allowed_hosts=["localhost", "127.0.0.1", "testserver"],
        allowed_origins=["http://localhost:5173", "http://testserver"],
    )


@pytest.fixture
def auth_client(auth_settings, monkeypatch):
    monkeypatch.setattr(google_auth, "libraries_installed", lambda: True)
    return TestClient(create_app(auth_settings), headers=ORIGIN, follow_redirects=False)


# ------------------------------------------------------------ Clave de sesión débil o vacía
def test_empty_session_secret_env_does_not_yield_empty_key(tmp_path):
    # CDM_SESSION_SECRET= (vacío) no debe convertirse en una clave HMAC vacía y conocida.
    s = Settings(data_dir=tmp_path / "data", session_secret="", session_secret_file=tmp_path / "k")
    assert len(session_key(s)) >= 32


def test_short_session_secret_rejected(tmp_path):
    with pytest.raises(ValidationError):
        Settings(data_dir=tmp_path / "data", session_secret="corta")


def test_empty_session_secret_file_rejected(tmp_path):
    key_file = tmp_path / "session_secret"
    key_file.write_text("\n", encoding="utf-8")  # p. ej. escritura interrumpida o creado a mano
    s = Settings(data_dir=tmp_path / "data", session_secret_file=key_file)
    with pytest.raises(RuntimeError):
        session_key(s)


def test_forged_cookie_with_empty_key_rejected(tmp_path, monkeypatch):
    key_file = tmp_path / "session_secret"
    key_file.write_text("", encoding="utf-8")
    s = Settings(
        data_dir=tmp_path / "data",
        auth_enabled=True,
        auth_allowed_emails=["yo@example.com"],
        session_secret_file=key_file,
    )
    with pytest.raises(RuntimeError):
        create_app(s)


# ------------------------------------------------------------ Cookies malformadas
@pytest.mark.parametrize("token", ["\xe9.abc", "abc.\xe9", "abc.", ".", "a.b.c"])
def test_unsign_malformed_tokens(token):
    assert unsign(token, b"k" * 32) is None


def test_non_ascii_session_cookie_is_401_not_500(auth_client):
    # Otra app en localhost (cualquier puerto) puede fijar cookies para "localhost".
    r = auth_client.get("/api/tasks", headers={"Cookie": f"{SESSION_COOKIE}=x.\xe9".encode("latin-1")})
    assert r.status_code == 401


# ------------------------------------------------------------ Separación de propósito de tokens
def test_oauth_token_cannot_be_used_as_session(auth_client):
    key = SECRET.encode()
    oauth_like = sign({"email": "yo@example.com", "state": "s", "cv": "v"}, key, 600, purpose="oauth")
    auth_client.cookies.set(SESSION_COOKIE, oauth_like)
    assert auth_client.get("/api/tasks").status_code == 401


def test_session_token_cannot_be_used_as_oauth_state(auth_client, monkeypatch):
    key = SECRET.encode()
    session_like = sign({"email": "yo@example.com", "state": "s", "cv": "v"}, key, 600)
    auth_client.cookies.set(OAUTH_COOKIE, session_like, path="/api/auth")
    r = auth_client.get("/api/auth/google/callback", params={"code": "c", "state": "s"})
    assert "auth_error=state" in r.headers["location"]


# ------------------------------------------------------------ Redirecciones a partir del Host
def test_host_with_userinfo_does_not_redirect_off_site(auth_client):
    # Regresión: un Host con "userinfo" no debe acabar en una redirección a otro sitio
    # (Starlette >= 1.x ya lo rechaza; _base_url además exige un origen permitido).
    evil_host = {"Host": "localhost:1@evil.example"}
    r = auth_client.get("/api/auth/google/callback", params={"error": "access_denied"}, headers=evil_host)
    assert "evil.example" not in r.headers.get("location", "")
    assert r.status_code == 400


def test_host_port_not_in_allowed_origins_rejected(auth_client):
    r = auth_client.get("/api/auth/google/login", headers={"Host": "localhost:9999"})
    assert r.status_code == 400


def test_allowed_host_redirects_back_to_web(auth_client):
    r = auth_client.get(
        "/api/auth/google/callback", params={"error": "access_denied"}, headers={"Host": "localhost:5173"}
    )
    assert r.headers["location"].startswith("http://localhost:5173/?auth_error=denied")


# ------------------------------------------------------------ CSRF sin cabecera Origin
def test_cross_site_post_without_origin_rejected(settings):
    c = TestClient(create_app(settings), base_url="http://localhost")
    r = c.post("/api/tasks", json={"title": "x"}, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403


def test_same_origin_post_without_origin_allowed(settings):
    c = TestClient(create_app(settings), base_url="http://localhost")
    r = c.post("/api/tasks", json={"title": "x"}, headers={"Sec-Fetch-Site": "same-origin"})
    assert r.status_code == 201


# ------------------------------------------------------------ Superficie pública
def test_testserver_host_not_trusted_in_production(tmp_path):
    c = TestClient(create_app(Settings(data_dir=tmp_path / "data")))  # Host: testserver
    assert c.get("/api/health").status_code == 400


def test_api_docs_hidden_when_auth_enabled(auth_client):
    assert auth_client.get("/api/docs").status_code == 404
    assert auth_client.get("/api/openapi.json").status_code == 404


# ------------------------------------------------------------ Escritura de secretos (S10)
def _leftovers(directory):
    return [p.name for p in directory.iterdir() if p.name.endswith(".tmp")]


def test_token_write_is_atomic(tmp_path, monkeypatch):
    """Un fallo a mitad de escritura no debe dejar el token anterior corrupto ni restos .tmp."""
    token = tmp_path / "secrets" / "google_token.json"
    token.parent.mkdir()
    token.write_text('{"refresh_token": "viejo"}', encoding="utf-8")

    def boom(*_args, **_kwargs):
        raise OSError("disco lleno")

    monkeypatch.setattr(google_auth.os, "replace", boom)
    with pytest.raises(OSError):
        google_auth.store_token(token, '{"token": "nuevo", "refresh_token": "nuevo"}')
    assert token.read_text("utf-8") == '{"refresh_token": "viejo"}'
    assert _leftovers(token.parent) == []


def test_token_write_replaces_content(tmp_path):
    token = tmp_path / "secrets" / "google_token.json"
    google_auth.store_token(token, '{"token": "a", "refresh_token": "r"}')
    google_auth.store_token(token, '{"token": "b"}')  # sin refresh token: se conserva el anterior
    assert '"token": "b"' in token.read_text("utf-8")
    assert '"refresh_token": "r"' in token.read_text("utf-8")
    assert _leftovers(token.parent) == []


@pytest.mark.skipif(os.name == "nt", reason="los permisos POSIX no aplican en Windows")
def test_secret_files_created_owner_only(tmp_path):
    token = tmp_path / "secrets" / "google_token.json"
    google_auth.store_token(token, '{"token": "a"}')
    s = Settings(data_dir=tmp_path / "data", session_secret_file=tmp_path / "secrets" / "session_secret")
    session_key(s)
    for path in (token, s.session_secret_file):
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_session_secret_not_overwritten_by_concurrent_start(tmp_path, monkeypatch):
    """Si otro proceso (CLI, --reload) crea la clave a la vez, se usa la suya: no se pisa."""
    path = tmp_path / "secrets" / "session_secret"
    other = "k" * 64
    real = auth_module.secrets.token_urlsafe

    def racing_token(n):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(other, encoding="utf-8")  # el otro proceso gana la carrera
        return real(n)

    monkeypatch.setattr(auth_module.secrets, "token_urlsafe", racing_token)
    key = session_key(Settings(data_dir=tmp_path / "data", session_secret_file=path))
    assert key == other.encode()
    assert path.read_text("utf-8") == other
    assert _leftovers(path.parent) == []
