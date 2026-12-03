from datetime import date, timedelta


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_task_crud_flow(client):
    r = client.post("/api/tasks", json={"title": "Diseñar API", "project": "CDM", "due": "2026-12-04"})
    assert r.status_code == 201
    task = r.json()
    assert task["id"] == "disenar-api"

    assert [t["id"] for t in client.get("/api/tasks", params={"project": "CDM"}).json()] == [task["id"]]

    r = client.patch(f"/api/tasks/{task['id']}", json={"status": "doing"})
    assert r.json()["status"] == "doing"

    projects = client.get("/api/projects").json()
    assert projects == [{"name": "CDM", "tasks_open": 1, "tasks_done": 0, "notes": 0}]

    assert client.delete(f"/api/tasks/{task['id']}").status_code == 204
    assert client.get(f"/api/tasks/{task['id']}").status_code == 404


def test_validation_errors(client):
    assert client.post("/api/tasks", json={"title": ""}).status_code == 422
    assert client.post("/api/tasks", json={"title": "x", "time": "25:00"}).status_code == 422
    assert client.get("/api/tasks/..%2F..%2Fsecreto").status_code in (400, 404)


def test_foreign_origin_cannot_write(client):
    r = client.post("/api/tasks", json={"title": "x"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_unknown_host_rejected(client):
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400


def test_security_headers(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"


def test_notes_crud(client):
    n = client.post("/api/notes", json={"title": "Ideas", "body": "# Hola"}).json()
    r = client.patch(f"/api/notes/{n['id']}", json={"pinned": True})
    assert r.json()["pinned"] is True


def test_daily_report(client, settings):
    today = date.today()
    client.post("/api/tasks", json={"title": "Atrasada", "due": (today - timedelta(days=2)).isoformat()})
    client.post("/api/tasks", json={"title": "De hoy", "due": today.isoformat(), "priority": "high"})
    r = client.post("/api/reports/daily")
    assert r.status_code == 201
    content = r.json()["content"]
    assert "Atrasada" in content and "De hoy" in content
    assert (settings.data_dir / "reports" / f"{today.isoformat()}.md").is_file()
    assert client.get("/api/reports").json() == [today.isoformat()]


def test_google_sync_disabled_by_default(client):
    assert client.post("/api/integrations/google/sync").status_code == 409
    assert client.get("/api/integrations").json()["google"]["enabled"] is False
