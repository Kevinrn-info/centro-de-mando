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


# ---------------------------------------------------------------- Oleada 1: contrato de errores
def _make(client, title="x"):
    return client.post("/api/tasks", json={"title": title}).json()["id"]


def test_patch_null_on_required_fields_is_422(client):
    task_id = _make(client)
    for field in ("title", "status", "priority"):
        r = client.patch(f"/api/tasks/{task_id}", json={field: None})
        assert r.status_code == 422, field
        assert isinstance(r.json()["detail"], str)
    note_id = client.post("/api/notes", json={"title": "n"}).json()["id"]
    assert client.patch(f"/api/notes/{note_id}", json={"title": None}).status_code == 422
    # Los campos opcionales sí se pueden vaciar.
    assert client.patch(f"/api/tasks/{task_id}", json={"due": None, "project": None}).status_code == 200


def test_corrupt_file_is_409_without_leaks(client, settings):
    (settings.data_dir / "tasks" / "rota.md").write_text("---\ntitle: [oops\n---\n", encoding="utf-8")
    for call in (
        lambda: client.get("/api/tasks/rota"),
        lambda: client.patch("/api/tasks/rota", json={"status": "done"}),
    ):
        r = call()
        assert r.status_code == 409
        body = r.text
        assert "oops" not in body and str(settings.data_dir) not in body
    assert client.get("/api/tasks").json() == []
    assert client.delete("/api/tasks/rota").status_code == 204


def test_get_task_limits_do_not_hide_long_body(client, settings):
    (settings.data_dir / "tasks" / "larga.md").write_text(
        "---\ntitle: Larga\n---\n" + "x" * 60_000, encoding="utf-8"
    )
    assert [t["id"] for t in client.get("/api/tasks").json()] == ["larga"]
    # La entrada de la API sigue limitada.
    assert client.post("/api/tasks", json={"title": "y", "body": "x" * 60_000}).status_code == 422


def test_input_models_keep_limits_and_ignore_extras(client):
    assert client.post("/api/tasks", json={"title": "x" * 201}).status_code == 422
    assert client.post("/api/tasks", json={"title": "ok", "tags": ["a"] * 21}).status_code == 422
    r = client.post("/api/tasks", json={"title": "ok", "hacker": "1"})
    assert r.status_code == 201 and "hacker" not in r.json()


def test_validation_error_detail_is_text_without_input_echo(client):
    r = client.post("/api/tasks", json={"title": "x", "time": "secreto-99"})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    assert "secreto-99" not in r.json()["detail"]


def test_invalid_ids_are_400_or_404(client):
    assert client.get("/api/tasks/Mayus").status_code == 400
    assert client.get("/api/notes/no-existe").status_code == 404


def test_importing_main_has_no_side_effects():
    import app.main as main

    assert not hasattr(main, "app") and callable(main.create_app)


def test_daily_report_write_is_atomic_and_leaves_no_temp(client, settings):
    assert client.post("/api/reports/daily").status_code == 201
    assert not list((settings.data_dir / "reports").glob(".*.tmp"))
