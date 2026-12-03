from datetime import date

import pytest

from app import cli
from app.config import Settings
from app.models import Task, TaskCreate
from app.services import sync
from app.storage import MarkdownStore, Repository


@pytest.fixture
def cli_settings(tmp_path, monkeypatch):
    s = Settings(data_dir=tmp_path / "data")
    monkeypatch.setattr(cli, "get_settings", lambda: s)
    return s


def test_daily_report_command(cli_settings, capsys):
    Repository(MarkdownStore(cli_settings.data_dir / "tasks"), Task).create(TaskCreate(title="Hola"))
    assert cli.main(["daily-report", "--date", "2026-12-05"]) == 0
    assert (cli_settings.data_dir / "reports" / "2026-12-05.md").is_file()
    assert "Reporte generado" in capsys.readouterr().out


def test_daily_report_defaults_to_today(cli_settings):
    assert cli.main(["daily-report"]) == 0
    assert (cli_settings.data_dir / "reports" / f"{date.today().isoformat()}.md").is_file()


def test_daily_report_rejects_bad_date(cli_settings, capsys):
    assert cli.main(["daily-report", "--date", "ayer"]) == 2
    assert "AAAA-MM-DD" in capsys.readouterr().err


def test_unknown_command_exits_with_usage():
    with pytest.raises(SystemExit):
        cli.main(["nada"])


def test_google_sync_requires_enabling(cli_settings, capsys):
    assert cli.main(["google-sync"]) == 1
    assert "CDM_GOOGLE_ENABLED" in capsys.readouterr().err


def test_google_sync_exit_code_reflects_errors(tmp_path, monkeypatch):
    s = Settings(data_dir=tmp_path / "data", google_enabled=True)
    monkeypatch.setattr(cli, "get_settings", lambda: s)
    monkeypatch.setattr(sync, "build_google_providers", lambda _s: (None, None))
    monkeypatch.setattr(sync, "push_all", lambda *_: sync.SyncResult(errors=["x: Boom"]))
    assert cli.main(["google-sync"]) == 1
    monkeypatch.setattr(sync, "push_all", lambda *_: sync.SyncResult(tasks_pushed=1))
    assert cli.main(["google-sync"]) == 0
