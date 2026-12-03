from datetime import date

import pytest

from app.models import Task, TaskCreate, TaskUpdate
from app.storage import InvalidIdError, MarkdownStore, Repository, parse_markdown, slugify


@pytest.fixture
def repo(tmp_path):
    return Repository(MarkdownStore(tmp_path / "tasks"), Task)


def test_slugify_handles_accents():
    assert slugify("Revisión del diseño ¡ya!") == "revision-del-diseno-ya"


def test_create_read_update_delete(repo, tmp_path):
    t = repo.create(TaskCreate(title="Configurar repo", due=date(2026, 12, 5), time="10:30"))
    assert t.id == "configurar-repo"
    raw = (tmp_path / "tasks" / "configurar-repo.md").read_text("utf-8")
    assert raw.startswith("---\n") and "title: Configurar repo" in raw

    t2 = repo.update(t.id, TaskUpdate(status="done", body="Hecho"))
    assert t2.status == "done" and t2.body == "Hecho" and t2.time == "10:30"

    repo.delete(t.id)
    assert repo.list() == []
    assert list((tmp_path / ".trash" / "tasks").glob("configurar-repo.*.md"))


def test_duplicate_titles_get_unique_ids(repo):
    a = repo.create(TaskCreate(title="Igual"))
    b = repo.create(TaskCreate(title="Igual"))
    assert (a.id, b.id) == ("igual", "igual-2")


@pytest.mark.parametrize("bad", ["../secreto", "..\\x", "A B", "", "con/barra", "x" * 200])
def test_rejects_unsafe_ids(repo, bad):
    with pytest.raises(InvalidIdError):
        repo.store.path_for(bad)


def test_handwritten_spanish_file_is_understood(repo, tmp_path):
    (tmp_path / "tasks" / "a-mano.md").write_text(
        "---\ntitle: Escrita a mano\nstatus: en progreso\npriority: alta\n"
        "time: 10:30\ntags: uno, dos\n---\nCuerpo\n",
        encoding="utf-8",
    )
    t = repo.get("a-mano")
    assert (t.status, t.priority, t.time, t.tags) == ("doing", "high", "10:30", ["uno", "dos"])


def test_invalid_file_is_skipped_not_fatal(repo, tmp_path):
    (tmp_path / "tasks" / "rota.md").write_text("---\nstatus: [\n---\n", encoding="utf-8")
    repo.create(TaskCreate(title="Buena"))
    assert [t.id for t in repo.list()] == ["buena"]


def test_yaml_is_loaded_safely():
    with pytest.raises(Exception):  # noqa: B017
        parse_markdown("---\nx: !!python/object/apply:os.system ['echo hack']\n---\n")


# ---------------------------------------------------------------- Oleada 1 (B1, B3, B4, S9, B10/B11)
def _write(tmp_path, name, text, **kw):
    path = tmp_path / "tasks" / name
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8", **kw)
    return path


def test_bom_file_keeps_frontmatter(repo, tmp_path):
    _write(tmp_path, "bom.md", b"\xef\xbb\xbf---\ntitle: Hola\nstatus: done\n---\ncuerpo\n")
    t = repo.get("bom")
    assert (t.title, t.status, t.body) == ("Hola", "done", "cuerpo")


def test_read_model_does_not_hide_files_over_input_limits(repo, tmp_path):
    _write(
        tmp_path,
        "limites.md",
        "---\ntitle: Larga\nduration: 3\nproject: 2026\ntags: [1, dos]\n---\n" + "x" * 60_000,
    )
    [t] = repo.list()
    assert (t.duration, t.project, t.tags, len(t.body)) == (3, "2026", ["1", "dos"], 60_000)


def test_unknown_frontmatter_keys_survive_rewrite(repo, tmp_path):
    _write(tmp_path, "mia.md", "---\ntitle: A\nmi_clave: valor\n---\n")
    repo.update("mia", TaskUpdate(status="done"))
    assert "mi_clave: valor" in (tmp_path / "tasks" / "mia.md").read_text("utf-8")


def test_corrupt_file_raises_generic_error_without_leaking(repo, tmp_path):
    from app.storage import CorruptFileError

    _write(tmp_path, "rota.md", "---\ntitle: [oops\n---\n")
    with pytest.raises(CorruptFileError) as exc:
        repo.get("rota")
    assert "oops" not in str(exc.value) and str(tmp_path) not in str(exc.value)
    with pytest.raises(CorruptFileError):
        repo.update("rota", TaskUpdate(status="done"))
    repo.delete("rota")  # un archivo dañado se puede borrar (va a la papelera)


def test_oversized_file_is_rejected(repo, tmp_path):
    from app.storage import CorruptFileError
    from app.storage.markdown_store import MAX_FILE_BYTES

    _write(tmp_path, "enorme.md", "---\ntitle: X\n---\n" + "a" * (MAX_FILE_BYTES + 1))
    with pytest.raises(CorruptFileError):
        repo.get("enorme")
    assert repo.list() == []


def test_yaml_aliases_rejected_billion_laughs():
    bomb = (
        "---\na: &a [x, x, x, x, x, x, x, x, x]\nb: &b [*a, *a, *a, *a, *a, *a, *a, *a, *a]\n"
        "c: &c [*b, *b, *b, *b, *b, *b, *b, *b, *b]\nd: [*c, *c, *c, *c, *c, *c, *c, *c, *c]\n---\n"
    )
    with pytest.raises(Exception, match="alias"):
        parse_markdown(bomb)


def test_written_files_have_no_yaml_anchors(repo, tmp_path):
    repo.create(TaskCreate(title="Sin anclas"))  # created y updated comparten el mismo datetime
    raw = (tmp_path / "tasks" / "sin-anclas.md").read_text("utf-8")
    assert "&id" not in raw and "*id" not in raw
    assert repo.get("sin-anclas").created is not None


def test_create_is_exclusive_and_leaves_no_temp_files(repo, tmp_path):
    ids = [repo.create(TaskCreate(title="Dup")).id for _ in range(3)]
    assert ids == ["dup", "dup-2", "dup-3"]
    assert not list((tmp_path / "tasks").glob(".*.tmp"))
    assert all((tmp_path / "tasks" / f"{i}.md").stat().st_size > 0 for i in ids)


def test_atomic_write_cleans_tmp_on_failure(tmp_path, monkeypatch):
    from app.storage import atomic_write_text
    from app.storage import markdown_store as ms

    def boom(*_a, **_k):
        raise OSError("fallo simulado")

    monkeypatch.setattr(ms.os, "replace", boom)
    with pytest.raises(OSError):
        atomic_write_text(tmp_path / "x.md", "hola")
    assert list(tmp_path.iterdir()) == []


def test_reserved_windows_names_get_suffix(repo):
    assert repo.create(TaskCreate(title="Con")).id == "con-item"


# ---------------------------------------------------------------- Oleada 2 (bajas)
def test_empty_frontmatter_is_understood():
    assert parse_markdown("---\n---\ncuerpo") == ({}, "cuerpo")
    assert parse_markdown("---\r\n---\r\n") == ({}, "")


def test_trash_keeps_every_copy_even_in_the_same_second(repo, tmp_path):
    for _ in range(3):
        repo.delete(repo.create(TaskCreate(title="Igual")).id)
    assert len(list((tmp_path / ".trash" / "tasks").glob("igual.*.md"))) == 3


def test_daily_report_orders_by_priority_not_alphabetically():
    from app.services.reports import build_daily_report

    today = date(2026, 12, 5)
    mk = lambda i, p: Task(id=i, title=i, due=today, time="09:00", priority=p)  # noqa: E731
    out = build_daily_report([mk("tm", "medium"), mk("tl", "low"), mk("th", "high")], today)
    section = out.split("## 📅 Para hoy")[1].split("##")[0]
    assert section.index("**th**") < section.index("**tm**") < section.index("**tl**")


def test_frontmatter_is_block_style_even_without_lists():
    """Regresión: con default_flow_style=None, un frontmatter sin listas salía en una sola línea."""
    from datetime import datetime, timedelta, timezone

    from app.storage.markdown_store import dump_markdown

    meta = {
        "title": "Bienvenida — cómo funciona",
        "pinned": True,
        "updated": datetime(2026, 12, 3, 17, 26, 13, tzinfo=timezone(timedelta(hours=-6))),
    }
    text = dump_markdown(meta, "cuerpo")
    assert "{" not in text and "!!timestamp" not in text
    assert "title: Bienvenida — cómo funciona\n" in text
    assert "updated: 2026-12-03 17:26:13-06:00\n" in text
    assert parse_markdown(text)[0]["pinned"] is True


def test_lists_stay_inline_in_block_frontmatter():
    from app.storage.markdown_store import dump_markdown

    text = dump_markdown({"title": "x", "tags": ["git", "infra"]}, "")
    assert "title: x\ntags: [git, infra]\n" in text
