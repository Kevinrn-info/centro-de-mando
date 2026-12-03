import asyncio
from types import SimpleNamespace

from app.api import routes
from app.config import Settings
from app.main import create_app
from app.services import watcher
from app.services.watcher import ChangeBroadcaster, WatcherStatus, kinds_from_paths, watch_data_dir


def test_broadcaster_subscribe_publish_unsubscribe():
    b = ChangeBroadcaster()
    q = b.subscribe()
    b.publish({"kinds": ["tasks"]})
    assert q.get_nowait() == {"kinds": ["tasks"]} and b.subscriber_count == 1
    b.unsubscribe(q)
    b.unsubscribe(q)  # idempotente
    assert b.subscriber_count == 0


def test_slow_client_does_not_block_others():
    b = ChangeBroadcaster()
    slow, fast = b.subscribe(), b.subscribe()
    for _ in range(150):
        b.publish({"n": 1})
        fast.get_nowait()
    assert slow.full() and fast.empty()


def test_kinds_from_paths(tmp_path):
    root = tmp_path.resolve()
    paths = [
        str(root / "tasks" / "a.md"),
        str(root / "notes" / "b.md"),
        str(root / "tasks" / ".a.md.tmp"),
        str(root / ".trash" / "tasks" / "c.md"),
        str(root / "otra" / "d.md"),
        str(tmp_path.parent / "fuera.md"),
    ]
    assert kinds_from_paths(root, paths) == {"tasks", "notes"}


def test_watcher_retries_with_backoff_and_publishes(tmp_path, monkeypatch):
    calls = {"n": 0}

    async def fake_awatch(root, stop_event, **_):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("se cayó")
        yield {(1, str(root / "tasks" / "a.md"))}
        stop_event.set()

    monkeypatch.setattr(watcher, "awatch", fake_awatch)

    async def run():
        b, status, stop = ChangeBroadcaster(), WatcherStatus(), asyncio.Event()
        q = b.subscribe()
        await asyncio.wait_for(
            watch_data_dir(tmp_path, b, stop, status=status, backoff=(0.01, 0.02)), timeout=5
        )
        return q.get_nowait(), status

    event, status = asyncio.run(run())
    assert event["kinds"] == ["tasks"] and status.restarts >= 1 and status.alive is False
    assert calls["n"] == 2


def test_health_reports_watcher_without_listeners(tmp_path):
    from fastapi.testclient import TestClient

    app = create_app(Settings(data_dir=tmp_path / "d", allowed_hosts=["testserver"]))
    body = TestClient(app).get("/api/health").json()
    assert body == {"status": "ok", "watcher_alive": False}
    app.state.watcher_status.alive = True
    assert TestClient(app).get("/api/health").json()["watcher_alive"] is True


def test_sse_stream_subscribes_inside_generator_and_stops_on_shutdown(tmp_path):
    app = create_app(Settings(data_dir=tmp_path / "d"))

    async def run():
        async def never_disconnected():
            return False

        request = SimpleNamespace(app=app, is_disconnected=never_disconnected)
        resp = await routes.events(request)
        # Aún no se ha empezado a iterar: no hay suscriptor (no se filtra una cola).
        assert app.state.broadcaster.subscriber_count == 0
        it = resp.body_iterator
        assert (await it.__anext__()).startswith("retry")
        assert "ready" in await it.__anext__()
        assert app.state.broadcaster.subscriber_count == 1
        app.state.broadcaster.publish({"kinds": ["tasks"]})
        assert "event: change" in await it.__anext__()
        app.state.stop_event.set()  # apagado: el stream termina solo
        rest = [chunk async for chunk in it]
        assert rest == [] and app.state.broadcaster.subscriber_count == 0

    asyncio.run(run())
