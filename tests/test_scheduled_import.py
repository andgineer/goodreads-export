"""Test the CLI, local health and serialized import with external services stubbed."""

from datetime import datetime
from pathlib import Path

import pytest
from click.testing import CliRunner
from filelock import FileLock

from goodreads_export import scheduled_import as scheduled
from goodreads_export.main import main

EXPORT = (
    "Title,Author,Book Id,My Rating,My Review,Bookshelves,ISBN,ISBN13\n"
    "Sample Book,Sample Author,123,4,A good read,read,,\n"
)


def local(day: int, hour: int = 3, minute: int = 0) -> float:
    return datetime(2026, 12, day, hour, minute).timestamp()


def test_csv_import_skips_browser_setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def unexpected_browser() -> None:
        pytest.fail("CSV import started Playwright")

    monkeypatch.setattr(scheduled.browser, "async_playwright", unexpected_browser)
    csv = tmp_path / "export.csv"
    csv.write_text(EXPORT, encoding="utf-8")
    result = CliRunner().invoke(main, ["import", str(tmp_path), "-i", str(csv)])
    assert result.exit_code == 0, result.output


@pytest.fixture
def job(tmp_path, monkeypatch):
    folder = tmp_path / "books with spaces"
    folder.mkdir()
    directory = tmp_path / "app data"
    monkeypatch.setenv("GOODREADS_EXPORT_DATA_DIR", str(directory))
    monkeypatch.setattr(scheduled, "time", lambda: local(1))
    monkeypatch.setattr(scheduled.automation, "resolve_executable", lambda **_: tmp_path / "cli")
    monkeypatch.setattr(scheduled.automation, "install", lambda *_, **__: directory / "logs")
    monkeypatch.setattr(scheduled.automation, "uninstall", lambda _: None)
    monkeypatch.setattr(scheduled.browser, "ensure_authenticated", lambda *_, **__: None)
    monkeypatch.setattr(
        scheduled.browser,
        "download_export",
        lambda _, dest, **__: dest.write_text(EXPORT, encoding="utf-8"),
    )
    return CliRunner(), folder, directory


def test_schedule_and_repeated_export_are_idempotent(job, monkeypatch):
    runner, folder, directory = job
    profiles = []
    monkeypatch.setattr(
        scheduled.browser, "ensure_authenticated", lambda profile, **_: profiles.append(profile)
    )
    installed = []

    def install(data, executable, **kwargs):
        installed.append((data, executable, kwargs))
        return data / "logs"

    monkeypatch.setattr(scheduled.automation, "install", install)
    result = runner.invoke(main, ["schedule", "set", str(folder)])
    assert result.exit_code == 0, result.output
    assert installed[0][2] == {"weekday": "Fri", "hour": 3, "minute": 0}
    first = {path.relative_to(folder): path.read_bytes() for path in folder.rglob("*.md")}
    assert len(first) == 2
    assert runner.invoke(main, ["sync"]).exit_code == 0
    assert {path.relative_to(folder): path.read_bytes() for path in folder.rglob("*.md")} == first

    result = runner.invoke(
        main,
        ["schedule", "set", str(folder), "--weekday", "tue", "--time", "18:30", "-b", "default"],
    )
    assert result.exit_code == 0, result.output
    assert installed[1][2] == {"weekday": "Tue", "hour": 18, "minute": 30}
    assert profiles == [directory / "profile"] * 2
    assert "Tue at 18:30" in runner.invoke(main, ["schedule", "get"]).output
    assert runner.invoke(main, ["schedule", "delete"]).exit_code == 0
    assert runner.invoke(main, ["status"]).exit_code == 1
    assert len(list(folder.rglob("*.md"))) == 2


def test_fixed_clock_health_does_not_hide_previous_overdue(tmp_path):
    settings = scheduled.Schedule(str(tmp_path), "Fri", "03:00", local(1))
    state = scheduled.State(settings)
    assert scheduled.health(state, local(1, 3, 10))[0] == 0
    assert scheduled.health(state, local(1, 3, 26))[0] == 1
    state.last_success = local(1)
    assert scheduled.health(state, local(4, 2, 59))[0] == 0
    assert scheduled.health(state, local(4, 3, 5))[0] == 0
    assert scheduled.health(state, local(4, 3, 26))[0] == 1
    assert scheduled.health(state, local(11, 3, 5))[0] == 1
    state.last_success = local(11, 3, 6)
    assert scheduled.health(state, local(11, 3, 7))[0] == 0


def test_login_state_and_deferred_alert_survive_restart(job, monkeypatch):
    runner, folder, directory = job
    assert runner.invoke(main, ["schedule", "set", str(folder)]).exit_code == 0

    def expired(*_, **__):
        raise scheduled.browser.LoginRequired("Sign-in page shown.")

    notifications = iter((False, True))

    def notify():
        return next(notifications)

    monkeypatch.setattr(scheduled.browser, "download_export", expired)
    monkeypatch.setattr(scheduled.browser, "notify_login_required", notify)
    assert runner.invoke(main, ["sync"]).exit_code == 1
    assert not scheduled.read_state(directory).login_alert_sent
    status = runner.invoke(main, ["status"])
    assert status.exit_code == 1
    assert "Login required" in status.output and "goodreads-export login" in status.output
    assert runner.invoke(main, ["sync"]).exit_code == 1
    assert scheduled.read_state(directory).login_alert_sent

    def outage(*_, **__):
        raise scheduled.browser.BrowserError("Site unavailable")

    monkeypatch.setattr(scheduled.browser, "download_export", outage)
    assert runner.invoke(main, ["sync"]).exit_code == 1
    assert "Download failed" in runner.invoke(main, ["status"]).output
    monkeypatch.setattr(scheduled.browser, "download_export", expired)
    assert runner.invoke(main, ["sync"]).exit_code == 1
    assert "Login required" in runner.invoke(main, ["status"]).output

    monkeypatch.setattr(
        scheduled.browser,
        "download_export",
        lambda _, dest, **__: dest.write_text(EXPORT, encoding="utf-8"),
    )
    assert runner.invoke(main, ["login"]).exit_code == 0
    assert runner.invoke(main, ["status"]).exit_code == 0


def test_native_trigger_catches_latest_due_once(job, monkeypatch):
    runner, folder, directory = job
    assert runner.invoke(main, ["schedule", "set", str(folder)]).exit_code == 0
    monkeypatch.setattr(scheduled, "time", lambda: local(14))
    downloads = []

    def download(_, dest, *, visible_fallback, retry_opening):
        assert not visible_fallback
        assert retry_opening
        downloads.append(dest)
        dest.write_text(EXPORT, encoding="utf-8")

    monkeypatch.setattr(scheduled.browser, "download_export", download)
    assert runner.invoke(main, ["sync", "--scheduled"]).exit_code == 0
    assert runner.invoke(main, ["sync", "--scheduled"]).exit_code == 0
    assert len(downloads) == 1 and not downloads[0].exists()
    assert scheduled.read_state(directory).last_success == local(14)


def test_manual_sync_reports_unopened_page_without_retrying(job, monkeypatch):
    runner, folder, _ = job
    assert runner.invoke(main, ["schedule", "set", str(folder)]).exit_code == 0

    def unavailable(*_, retry_opening, **__):
        assert not retry_opening
        raise scheduled.browser.ExportPageUnavailableError("Page did not open.")

    monkeypatch.setattr(scheduled.browser, "download_export", unavailable)
    result = runner.invoke(main, ["sync"])
    assert result.exit_code == 1 and "Page did not open." in result.output


def test_bad_csv_failed_import_and_overlap(job, monkeypatch):
    runner, folder, directory = job
    assert runner.invoke(main, ["schedule", "set", str(folder)]).exit_code == 0
    first = {path: path.read_bytes() for path in folder.rglob("*.md")}
    with FileLock(str(directory / "import.lock")):
        overlap = runner.invoke(main, ["login"])
        assert overlap.exit_code == 1 and "in progress" in overlap.output

    monkeypatch.setattr(
        scheduled.browser,
        "download_export",
        lambda _, dest, **__: dest.write_text("<html>", encoding="utf-8"),
    )
    assert runner.invoke(main, ["sync"]).exit_code == 1
    assert "CSV validation failed" in runner.invoke(main, ["status"]).output
    assert {path: path.read_bytes() for path in folder.rglob("*.md")} == first

    monkeypatch.setattr(
        scheduled.browser,
        "download_export",
        lambda _, dest, **__: dest.write_text(EXPORT, encoding="utf-8"),
    )
    settings = scheduled.read_state(directory)
    monkeypatch.setattr(scheduled, "time", lambda: local(4))

    def fail(*_):
        raise OSError("Folder is read-only")

    with pytest.raises(scheduled.ScheduleError, match="Markdown import failed"):
        scheduled.sync(fail)
    assert scheduled.read_state(directory).last_success == settings.last_success


def test_reinstall_failure_restores_state_and_new_target_starts_fresh(job, tmp_path, monkeypatch):
    runner, folder, directory = job
    assert runner.invoke(main, ["schedule", "set", str(folder)]).exit_code == 0
    old = (directory / "schedule.json").read_bytes()
    new = tmp_path / "second library"
    new.mkdir()
    install = scheduled.automation.install

    def fail(*_, **__):
        raise RuntimeError("native installation failed")

    monkeypatch.setattr(scheduled.automation, "install", fail)
    assert runner.invoke(main, ["schedule", "set", str(new)]).exit_code == 1
    assert (directory / "schedule.json").read_bytes() == old

    def fail_download(*_, **__):
        raise scheduled.browser.BrowserError("site unavailable")

    monkeypatch.setattr(scheduled.automation, "install", install)
    monkeypatch.setattr(scheduled.browser, "download_export", fail_download)
    assert runner.invoke(main, ["schedule", "set", str(new)]).exit_code == 1
    state = scheduled.read_state(directory)
    assert Path(state.schedule.target) == new
    assert state.last_success is None
    assert state.failure.step == "Download"


def test_reconfigure_with_expired_login_preserves_active_target(job, tmp_path, monkeypatch):
    runner, folder, directory = job
    assert runner.invoke(main, ["schedule", "set", str(folder)]).exit_code == 0
    new = tmp_path / "different target"
    new.mkdir()

    def expired(*_, **__):
        raise scheduled.browser.LoginRequired("Sign-in was not completed.")

    monkeypatch.setattr(scheduled.browser, "ensure_authenticated", expired)
    monkeypatch.setattr(scheduled.browser, "notify_login_required", lambda: False)
    result = runner.invoke(main, ["schedule", "set", str(new)])
    assert result.exit_code == 1 and "goodreads-export login" in result.output
    assert Path(scheduled.read_state(directory).schedule.target) == folder
    assert "Login required" in runner.invoke(main, ["status"]).output


def test_unreadable_state_reports_reinstall_without_writing(job):
    runner, _, directory = job
    directory.mkdir()
    path = directory / "schedule.json"
    path.write_bytes(b"\xff")
    result = runner.invoke(main, ["status"])
    assert result.exit_code == 1
    assert result.output == (
        "Cannot read the schedule. Reinstall it with goodreads-export schedule set BOOKS_FOLDER.\n"
    )
    assert path.read_bytes() == b"\xff"
