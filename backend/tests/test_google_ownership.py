"""Cuenta de sincronización (CDM_GOOGLE_SYNC_EMAIL), dueño del token e ids remotos propios."""

import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import Task
from app.providers import google as g
from app.providers import google_auth
from app.providers.google_auth import GoogleUnavailableError, OwnerPolicy
from app.services import auth as auth_service
from app.services import sync
from tests.test_sync import FakeHttpError, FakeService, _task

ORIGIN = {"Origin": "http://localhost:5173"}
SECRET = "clave-de-prueba-suficientemente-larga"


def make_settings(tmp_path, emails, **extra):
    client_secret = tmp_path / "secrets" / "client.json"
    client_secret.parent.mkdir(exist_ok=True)
    client_secret.write_text("{}", encoding="utf-8")
    return Settings(
        data_dir=tmp_path / "data",
        auth_enabled=True,
        auth_allowed_emails=emails,
        session_secret=SECRET,
        google_client_secret_file=client_secret,
        google_token_file=tmp_path / "secrets" / "token.json",
        allowed_hosts=["localhost", "127.0.0.1", "testserver"],
        allowed_origins=["http://localhost:5173", "http://testserver"],
        **extra,
    )


def login(settings, monkeypatch, email, token="nuevo"):
    monkeypatch.setattr(google_auth, "libraries_installed", lambda: True)
    monkeypatch.setattr(google_auth, "start_login", lambda *_: ("https://accounts.google.com/x", "st", "cv"))
    monkeypatch.setattr(
        google_auth,
        "finish_login",
        lambda *_: (
            {"email": email, "email_verified": True, "name": "N"},
            json.dumps({"token": token, "refresh_token": "r-" + token}),
        ),
    )
    c = TestClient(create_app(settings), headers=ORIGIN, follow_redirects=False)
    c.get("/api/auth/google/login")
    return c.get("/api/auth/google/callback", params={"code": "c", "state": "st"})


# ---------------------------------------------------------------- Política de guardado del token (U3)
def test_effective_sync_email(tmp_path):
    assert auth_service.effective_sync_email(make_settings(tmp_path, ["a@x.com"])) == "a@x.com"
    assert auth_service.effective_sync_email(make_settings(tmp_path, ["a@x.com", "b@x.com"])) is None
    s = make_settings(tmp_path, ["a@x.com", "b@x.com"], google_sync_email=" B@X.com ")
    assert auth_service.effective_sync_email(s) == "b@x.com"


def test_single_allowed_email_saves_token_with_owner(tmp_path, monkeypatch):
    s = make_settings(tmp_path, ["yo@x.com"])
    assert login(s, monkeypatch, "yo@x.com").status_code == 303
    data = json.loads(s.google_token_file.read_text("utf-8"))
    assert data["cdm_owner"] == "yo@x.com" and data["token"] == "nuevo"


def test_second_authorized_email_does_not_replace_token(tmp_path, monkeypatch):
    s = make_settings(tmp_path, ["yo@x.com", "otro@x.com"], google_sync_email="yo@x.com")
    login(s, monkeypatch, "yo@x.com", token="mio")
    before = s.google_token_file.read_text("utf-8")
    r = login(s, monkeypatch, "otro@x.com", token="ajeno")
    assert r.status_code == 303 and r.headers["location"] == "http://testserver/"  # sí entra a la web
    assert s.google_token_file.read_text("utf-8") == before


def test_several_emails_without_sync_email_never_store_token(tmp_path, monkeypatch, caplog):
    s = make_settings(tmp_path, ["a@x.com", "b@x.com"])
    with caplog.at_level("WARNING"):
        assert login(s, monkeypatch, "a@x.com").status_code == 303
    assert not s.google_token_file.exists()
    assert "CDM_GOOGLE_SYNC_EMAIL" in caplog.text


def test_unauthorized_email_cannot_store_even_if_sync_email(tmp_path, monkeypatch):
    s = make_settings(tmp_path, ["a@x.com"], google_sync_email="intruso@x.com")
    r = login(s, monkeypatch, "intruso@x.com")
    assert "auth_error=not_allowed" in r.headers["location"] and not s.google_token_file.exists()


def test_refresh_token_is_not_inherited_from_another_account(tmp_path):
    token = tmp_path / "t.json"
    google_auth.store_token(token, json.dumps({"token": "a", "refresh_token": "ra"}), owner="a@x.com")
    google_auth.store_token(token, json.dumps({"token": "b"}), owner="b@x.com")
    data = json.loads(token.read_text("utf-8"))
    assert data["cdm_owner"] == "b@x.com" and "refresh_token" not in data
    google_auth.store_token(token, json.dumps({"token": "b2", "refresh_token": "rb"}), owner="b@x.com")
    google_auth.store_token(token, json.dumps({"token": "b3"}), owner="b@x.com")  # misma cuenta: se conserva
    assert json.loads(token.read_text("utf-8"))["refresh_token"] == "rb"


# ---------------------------------------------------------------- El dueño se verifica al usar el token
def test_owner_policy():
    assert OwnerPolicy(enforce=False).allows(None)
    assert OwnerPolicy(True, "a@x.com").allows("A@X.com")
    assert not OwnerPolicy(True, "a@x.com").allows("b@x.com")
    assert not OwnerPolicy(True, "a@x.com").allows(None)  # token sin dueño (antiguo): hay que reautorizar
    assert not OwnerPolicy(True, None).allows("a@x.com")  # varios correos sin cuenta de sync


def test_load_credentials_rejects_other_owner_without_leaking_path(tmp_path):
    token = tmp_path / "secretos-privados" / "t.json"
    token.parent.mkdir()
    token.write_text(json.dumps({"token": "x", "cdm_owner": "otro@x.com"}), encoding="utf-8")
    with pytest.raises(GoogleUnavailableError) as exc:
        google_auth.load_credentials(token, OwnerPolicy(True, "yo@x.com"))
    assert "secretos-privados" not in str(exc.value) and str(tmp_path) not in str(exc.value)


def test_google_error_messages_have_no_absolute_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(google_auth, "libraries_installed", lambda: True)
    missing = tmp_path / "carpeta-privada" / "client.json"
    for call in (
        lambda: google_auth._web_flow(missing, "http://x/cb"),
        lambda: google_auth.run_consent_flow(missing, tmp_path / "t.json"),
        lambda: google_auth.load_credentials(tmp_path / "carpeta-privada" / "t.json"),
    ):
        with pytest.raises(GoogleUnavailableError) as exc:
            call()
        assert "carpeta-privada" not in str(exc.value)


def test_sync_endpoint_409_when_token_belongs_to_someone_else(tmp_path):
    s = make_settings(tmp_path, ["yo@x.com"], google_enabled=True)
    s.google_token_file.write_text(json.dumps({"token": "x", "cdm_owner": "otro@x.com"}), encoding="utf-8")
    c = TestClient(create_app(s), headers=ORIGIN)
    c.cookies.set("cdm_session", _session(c, "yo@x.com"))
    r = c.post("/api/integrations/google/sync")
    assert r.status_code == 409 and "otro@x.com" not in r.text and str(tmp_path) not in r.text


def _session(client, email):
    from app.auth import sign

    return sign({"email": email}, client.app.state.session_key, 3600)


# ---------------------------------------------------------------- Ids remotos propios
def _cal(monkeypatch, script):
    svc = FakeService(script)
    monkeypatch.setattr(g, "build_service", lambda *a, **k: svc)
    return g.GoogleCalendarProvider("x", "primary", "Europe/Madrid"), svc


def _tasks(monkeypatch, script):
    svc = FakeService(script)
    monkeypatch.setattr(g, "build_service", lambda *a, **k: svc)
    return g.GoogleTasksProvider("x"), svc


def test_event_with_deterministic_id_needs_no_lookup(monkeypatch):
    own = g.event_id_for("mi-tarea")
    prov, svc = _cal(monkeypatch, {})
    prov.upsert_event(_task(google_event_id=own))
    assert [c[0] for c in svc.calls] == ["patch"]


def test_foreign_event_id_is_never_patched_or_deleted(monkeypatch):
    ajeno = {"extendedProperties": {"private": {"cdm_id": "otra-tarea"}}}
    prov, svc = _cal(monkeypatch, {"get": ajeno})
    with pytest.raises(g.ForeignRemoteError):
        prov.upsert_event(_task(google_event_id="evento-de-otro"))
    with pytest.raises(g.ForeignRemoteError):
        prov.delete_event("evento-de-otro", "mi-tarea")
    assert [c[0] for c in svc.calls] == ["get", "get"]  # nunca patch/delete


def test_legacy_event_with_matching_cdm_id_is_accepted(monkeypatch):
    mio = {"extendedProperties": {"private": {"cdm_id": "mi-tarea"}}}
    prov, svc = _cal(monkeypatch, {"get": mio})
    prov.upsert_event(_task(google_event_id="id-antiguo"))
    assert [c[0] for c in svc.calls] == ["get", "patch"]


def test_foreign_google_task_is_not_touched(monkeypatch):
    prov, svc = _tasks(monkeypatch, {"get": {"notes": "algo del usuario"}})
    with pytest.raises(g.ForeignRemoteError):
        prov.upsert_task(_task(google_task_id="t-ajena", time=None))
    with pytest.raises(g.ForeignRemoteError):
        prov.delete_task("t-ajena", "mi-tarea")
    other = {"get": {"notes": "x\n\n[cdm:otra-tarea]"}}
    prov, svc = _tasks(monkeypatch, other)
    with pytest.raises(g.ForeignRemoteError):
        prov.delete_task("t-1", "mi-tarea")
    assert all(c[0] == "get" for c in svc.calls)


def test_own_google_task_is_patched_and_deleted(monkeypatch):
    prov, svc = _tasks(monkeypatch, {"get": {"notes": "texto\n\n[cdm:mi-tarea]"}})
    assert prov.upsert_task(_task(google_task_id="t-1", time=None)) == "new-id"
    prov.delete_task("t-1", "mi-tarea")
    assert [c[0] for c in svc.calls] == ["get", "patch", "get", "delete"]


def test_google_task_always_carries_marker_within_limits():
    notes = g.task_to_google_task(Task(id="x", title="T", body="a" * 20_000))["notes"]
    assert notes.endswith("[cdm:x]") and len(notes) < 8000
    assert g.task_to_google_task(Task(id="x", title="T"))["notes"] == "[cdm:x]"


def test_push_all_records_foreign_remote_error_and_continues(tmp_path):
    from app.models import TaskCreate
    from app.storage import MarkdownStore, Repository

    repo = Repository(MarkdownStore(tmp_path / "tasks"), Task)
    repo.create(TaskCreate(title="Ajena", due="2026-12-05", time="10:00"))
    repo.create(TaskCreate(title="Normal"))
    repo.set_fields("ajena", google_event_id="evento-de-otro")

    class Cal:
        def upsert_event(self, task):
            raise g.ForeignRemoteError("no")

    class Tasks:
        def upsert_task(self, task):
            return "t-" + task.id

    res = sync.push_all(repo, Tasks(), Cal())
    assert res.errors == ["ajena: ForeignRemoteError"] and res.tasks_pushed == 1


def test_http_errors_still_use_status(monkeypatch):
    prov, _ = _cal(monkeypatch, {"get": FakeHttpError(404)})
    prov.delete_event("id-raro", "mi-tarea")  # ya no existe: nada que borrar


# ---------------------------------------------------------------- Config para Docker
def test_settings_accept_absolute_secret_paths_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("CDM_GOOGLE_CLIENT_SECRET_FILE", str(tmp_path / "run" / "client.json"))
    monkeypatch.setenv("CDM_GOOGLE_TOKEN_FILE", str(tmp_path / "state" / "token.json"))
    monkeypatch.setenv("CDM_SESSION_SECRET_FILE", str(tmp_path / "run" / "session"))
    monkeypatch.setenv("CDM_GOOGLE_SYNC_EMAIL", "Yo@X.com")
    s = Settings()
    assert s.google_client_secret_file == tmp_path / "run" / "client.json"
    assert s.google_token_file == tmp_path / "state" / "token.json"
    assert s.session_secret_file == tmp_path / "run" / "session"
    assert s.google_sync_email == "yo@x.com"


def test_local_defaults_unchanged():
    s = Settings()
    assert s.google_token_file.name == "google_token.json" and s.google_token_file.parent.name == "secrets"
    assert s.google_sync_email is None
