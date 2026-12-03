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
