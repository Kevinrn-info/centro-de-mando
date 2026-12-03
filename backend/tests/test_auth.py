import json
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app.auth import SESSION_COOKIE, sign, unsign
from app.config import Settings
from app.main import create_app
from app.providers import google_auth

ORIGIN = {"Origin": "http://localhost:5173"}
SECRET = "clave-de-prueba-suficientemente-larga"


@pytest.fixture
def auth_settings(tmp_path):
    secret = tmp_path / "secrets" / "client.json"
    secret.parent.mkdir()
    secret.write_text("{}", encoding="utf-8")
    return Settings(
        data_dir=tmp_path / "data",
        auth_enabled=True,
        auth_allowed_emails=["Yo@Example.com"],
        session_secret=SECRET,
        google_client_secret_file=secret,
        google_token_file=tmp_path / "secrets" / "token.json",
        # TestClient usa Host "testserver": se declara como host y origen web de prueba.
        allowed_hosts=["localhost", "127.0.0.1", "testserver"],
        allowed_origins=["http://localhost:5173", "http://testserver"],
    )


@pytest.fixture
def auth_client(auth_settings, monkeypatch):
    monkeypatch.setattr(google_auth, "libraries_installed", lambda: True)
    monkeypatch.setattr(
        google_auth,
        "start_login",
        lambda *_: ("https://accounts.google.com/o/oauth2/auth?x=1", "estado-123", "verificador"),
    )
    return TestClient(create_app(auth_settings), headers=ORIGIN, follow_redirects=False)


def _login(client, monkeypatch, email="yo@example.com", verified=True):
    monkeypatch.setattr(
        google_auth,
        "finish_login",
        lambda *_: ({"email": email, "email_verified": verified, "name": "Yo"}, json.dumps({"token": "t"})),
    )
    r = client.get("/api/auth/google/login")
    assert r.status_code == 303 and r.headers["location"].startswith("https://accounts.google.com/")
    return client.get("/api/auth/google/callback", params={"code": "c", "state": "estado-123"})


def test_sign_roundtrip_and_tamper():
    key = b"k" * 32
    token = sign({"email": "a@b.c"}, key, 60)
    assert unsign(token, key)["email"] == "a@b.c"
    assert unsign(token, b"otra") is None
    body, mac = token.split(".")
    assert unsign(body + "x." + mac, key) is None
    assert unsign(sign({"email": "a@b.c"}, key, -1), key) is None


def test_auth_disabled_by_default(client):
    assert client.get("/api/auth/me").json()["enabled"] is False
    assert client.get("/api/tasks").status_code == 200


def test_api_requires_session(auth_client):
    assert auth_client.get("/api/health").status_code == 200
    assert auth_client.get("/api/tasks").status_code == 401
    assert auth_client.get("/api/events").status_code == 401
    me = auth_client.get("/api/auth/me").json()
    assert me == {"enabled": True, "authenticated": False, "user": None, "problem": None}


def test_full_login_flow(auth_client, auth_settings, monkeypatch):
    r = _login(auth_client, monkeypatch)
    assert r.status_code == 303 and r.headers["location"] == "http://testserver/"
    assert SESSION_COOKIE in r.cookies
    assert auth_settings.google_token_file.is_file()  # sincronización con Google autorizada

    me = auth_client.get("/api/auth/me").json()
    assert me["authenticated"] and me["user"] == {"email": "yo@example.com", "name": "Yo"}
    assert auth_client.get("/api/tasks").status_code == 200

    assert auth_client.post("/api/auth/logout").status_code == 204
    assert auth_client.get("/api/tasks").status_code == 401


def test_email_not_allowed(auth_client, auth_settings, monkeypatch):
    r = _login(auth_client, monkeypatch, email="otro@example.com")
    assert parse_qs(urlparse(r.headers["location"]).query)["auth_error"] == ["not_allowed"]
    assert SESSION_COOKIE not in r.cookies
    assert not auth_settings.google_token_file.exists()  # no se guarda el token de un extraño


def test_unverified_email_rejected(auth_client, monkeypatch):
    r = _login(auth_client, monkeypatch, verified=False)
    assert "auth_error=not_allowed" in r.headers["location"]


def test_callback_rejects_bad_state(auth_client):
    auth_client.get("/api/auth/google/login")
    r = auth_client.get("/api/auth/google/callback", params={"code": "c", "state": "otro"})
    assert "auth_error=state" in r.headers["location"]


def test_forged_cookie_rejected(auth_client):
    auth_client.cookies.set(SESSION_COOKIE, sign({"email": "yo@example.com"}, b"clave-falsa", 3600))
    assert auth_client.get("/api/tasks").status_code == 401


def test_login_reports_missing_setup(auth_settings, monkeypatch):
    monkeypatch.setattr(google_auth, "libraries_installed", lambda: False)
    c = TestClient(create_app(auth_settings), headers=ORIGIN, follow_redirects=False)
    assert c.get("/api/auth/me").json()["problem"] == "libraries"
    assert "auth_error=libraries" in c.get("/api/auth/google/login").headers["location"]
