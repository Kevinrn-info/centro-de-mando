"""Sincronización con Google (con fakes: sin red ni librerías de Google)."""

import pytest

from app.models import Task, TaskCreate, TaskUpdate
from app.providers import google as g
from app.services import sync
from app.storage import MarkdownStore, Repository


class FakeHttpError(Exception):
    def __init__(self, status, msg="boom"):
        super().__init__(msg)
        self.resp = type("R", (), {"status": status})()


class FakeTasks:
    def __init__(self):
        self.deleted, self.fail = [], set()

    def upsert_task(self, task):
        if task.id in self.fail:
            raise FakeHttpError(500, r"C:\secreto\token.json no accesible")
        return task.google_task_id or f"rt-{task.id}"

    def delete_task(self, remote_id, task_id):
        self.deleted.append(remote_id)


class FakeCal:
    def __init__(self):
        self.deleted = []

    def upsert_event(self, task):
        return task.google_event_id or f"re-{task.id}"

    def delete_event(self, remote_id, task_id):
        self.deleted.append(remote_id)


@pytest.fixture
def repo(tmp_path):
    return Repository(MarkdownStore(tmp_path / "tasks"), Task)


def test_routes_tasks_and_events_and_saves_remote_ids(repo):
    repo.create(TaskCreate(title="Con hora", due="2026-12-05", time="10:00"))
    repo.create(TaskCreate(title="Sin hora", due="2026-12-05"))
    res = sync.push_all(repo, FakeTasks(), FakeCal())
    assert (res.events_pushed, res.tasks_pushed, res.ok) == (1, 1, True)
    assert repo.get("con-hora").google_event_id == "re-con-hora"
    assert repo.get("sin-hora").google_task_id == "rt-sin-hora"


def test_second_push_is_idempotent(repo):
    repo.create(TaskCreate(title="Una", due="2026-12-05", time="10:00"))
    sync.push_all(repo, FakeTasks(), FakeCal())
    before = repo.get("una")
    res = sync.push_all(repo, FakeTasks(), FakeCal())
    after = repo.get("una")
    assert res.ok and after.google_event_id == before.google_event_id and after.updated == before.updated


def test_type_change_removes_old_remote_item(repo):
    t = repo.create(TaskCreate(title="Cambia", due="2026-12-05", time="10:00"))
    tasks, cal = FakeTasks(), FakeCal()
    sync.push_all(repo, tasks, cal)
    repo.update(t.id, TaskUpdate(time=None))  # quita la hora
    res = sync.push_all(repo, tasks, cal)
    assert cal.deleted == ["re-cambia"] and res.removed == 1
    after = repo.get("cambia")
    assert after.google_event_id is None and after.google_task_id == "rt-cambia"


def test_errors_are_isolated_and_sanitized(repo):
    repo.create(TaskCreate(title="Mala"))
    repo.create(TaskCreate(title="Buena"))
    tasks = FakeTasks()
    tasks.fail.add("mala")
    res = sync.push_all(repo, tasks, FakeCal())
    assert res.tasks_pushed == 1 and not res.ok
    assert res.errors == ["mala: FakeHttpError (HTTP 500)"]
    assert "secreto" not in " ".join(res.errors)


def test_only_one_sync_at_a_time(repo):
    assert sync._SYNC_LOCK.acquire(blocking=False)
    try:
        with pytest.raises(sync.SyncBusyError):
            sync.push_all(repo, FakeTasks(), FakeCal())
    finally:
        sync._SYNC_LOCK.release()
    sync.push_all(repo, FakeTasks(), FakeCal())  # el lock se libera siempre


def test_resolve_timezone(monkeypatch):
    monkeypatch.delenv("TZ", raising=False)
    assert sync.resolve_timezone("Europe/Madrid") == "Europe/Madrid"
    assert sync.resolve_timezone("No/Existe") == "UTC"
    assert sync.resolve_timezone(None) is None
    monkeypatch.setenv("TZ", "America/Bogota")
    assert sync.resolve_timezone(None) == "America/Bogota"
    monkeypatch.setenv("TZ", "CET-1CEST")  # formato POSIX: no es IANA
    assert sync.resolve_timezone(None) is None


# ---------------------------------------------------------------- Proveedores con servicio falso
class Call:
    def __init__(self, svc, name, kw):
        self.svc, self.name, self.kw = svc, name, kw

    def execute(self):
        self.svc.calls.append((self.name, self.kw))
        result = self.svc.script.get(self.name)
        if isinstance(result, Exception):
            raise result
        if isinstance(result, list):
            nxt = result.pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            return nxt
        return result or {"id": self.kw.get("eventId") or self.kw.get("body", {}).get("id", "new-id")}


class FakeService:
    def __init__(self, script=None):
        self.calls, self.script = [], script or {}

    def _api(self):
        svc = self

        class Api:
            def __getattr__(self, name):
                return lambda **kw: Call(svc, name, kw)

        return Api()

    events = tasks = _api


def _task(**kw):
    base = {"id": "mi-tarea", "title": "T", "due": "2026-12-05", "time": "09:30"}
    return Task(**{**base, **kw})


def _cal(monkeypatch, script):
    svc = FakeService(script)
    monkeypatch.setattr(g, "build_service", lambda *a, **k: svc)
    return g.GoogleCalendarProvider("x", "primary", "Europe/Madrid"), svc


def test_event_insert_uses_deterministic_id(monkeypatch):
    prov, svc = _cal(monkeypatch, {})
    eid = prov.upsert_event(_task())
    assert eid == g.event_id_for("mi-tarea") and svc.calls[0][0] == "insert"
    assert svc.calls[0][1]["body"]["id"] == eid
    assert set(eid) <= set("0123456789abcdefghijklmnopqrstuv") and 5 <= len(eid) <= 1024


def test_event_patch_404_reinserts(monkeypatch):
    own = g.event_id_for("mi-tarea")
    prov, svc = _cal(monkeypatch, {"patch": FakeHttpError(404)})
    assert prov.upsert_event(_task(google_event_id=own)) == own
    assert [c[0] for c in svc.calls] == ["patch", "insert"]


def test_event_insert_409_patches_and_confirms(monkeypatch):
    prov, svc = _cal(monkeypatch, {"insert": FakeHttpError(409)})
    prov.upsert_event(_task())
    name, kw = svc.calls[-1]
    assert name == "patch" and kw["body"]["status"] == "confirmed"


def test_event_other_errors_propagate(monkeypatch):
    prov, _ = _cal(monkeypatch, {"insert": FakeHttpError(403)})
    with pytest.raises(FakeHttpError):
        prov.upsert_event(_task())


def test_delete_ignores_already_gone(monkeypatch):
    own = g.event_id_for("mi-tarea")
    prov, _ = _cal(monkeypatch, {"delete": FakeHttpError(410)})
    prov.delete_event(own, "mi-tarea")
    prov2, _ = _cal(monkeypatch, {"delete": FakeHttpError(500)})
    with pytest.raises(FakeHttpError):
        prov2.delete_event(own, "mi-tarea")


def test_tasks_provider_patch_404_reinserts(monkeypatch):
    svc = FakeService(
        {"get": {"notes": "x\n\n[cdm:mi-tarea]"}, "patch": FakeHttpError(404), "insert": {"id": "nuevo"}}
    )
    monkeypatch.setattr(g, "build_service", lambda *a, **k: svc)
    prov = g.GoogleTasksProvider("x")
    assert prov.upsert_task(_task(google_task_id="viejo", time=None)) == "nuevo"


# ---------------------------------------------------------------- Mapeos
def test_task_to_google_task():
    body = g.task_to_google_task(_task(status="done", time=None, body="nota"))
    assert body["status"] == "completed" and body["due"] == "2026-12-05T00:00:00.000Z"
    assert body["notes"] == "nota\n\n[cdm:mi-tarea]"
    assert "due" not in g.task_to_google_task(_task(due=None, time=None))


def test_event_with_iana_timezone():
    ev = g.task_to_calendar_event(_task(duration=90, status="done"), "Europe/Madrid")
    assert ev["start"] == {"dateTime": "2026-12-05T09:30:00+01:00", "timeZone": "Europe/Madrid"}
    assert ev["end"]["dateTime"] == "2026-12-05T11:00:00+01:00"
    assert ev["summary"].startswith("✅ ") and ev["extendedProperties"]["private"]["cdm_id"] == "mi-tarea"


def test_event_without_timezone_uses_explicit_offset_not_a_bogus_name():
    ev = g.task_to_calendar_event(_task())
    assert "timeZone" not in ev["start"] and ev["start"]["dateTime"][-6] in "+-"


def test_event_requires_date_and_time():
    with pytest.raises(ValueError):
        g.task_to_calendar_event(_task(time=None))
