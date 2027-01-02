"""Test the machine-readable status with a temporary data directory and a fixed clock."""

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from click.testing import CliRunner

from goodreads_export import automation
from goodreads_export import scheduled_import as scheduled
from goodreads_export.main import main
from goodreads_export.version import VERSION

FIELDS = {
    "version",
    "browser_ready",
    "state",
    "message",
    "last_success",
    "next_due",
    "folder",
    "schedule",
    "templates",
    "command",
}


def local(day: int, hour: int = 3, minute: int = 0) -> float:
    return datetime(2026, 12, day, hour, minute).timestamp()


@pytest.fixture
def data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    directory = tmp_path / "app data"
    directory.mkdir()
    monkeypatch.setenv("GOODREADS_EXPORT_DATA_DIR", str(directory))
    monkeypatch.setattr(scheduled, "time", lambda: local(2))
    return directory


def write_record(directory: Path, folder: Path, **health: object) -> None:
    settings = {
        "target": str(folder),
        "weekday": "Fri",
        "local_time": "03:00",
        "configured_at": local(1),
    }
    record = json.dumps({"schedule": settings, **health})
    (directory / "schedule.json").write_text(record, encoding="utf-8")


def write_runner(directory: Path, executable: Path) -> None:
    runner = automation._runner(directory)
    runner.write_bytes(
        automation._runner_content(runner, executable, directory, directory / "logs")
    )


def run_json() -> tuple[int, dict]:
    result = CliRunner().invoke(main, ["status", "--json"])
    assert result.stderr == ""
    assert result.stdout.isascii()
    assert result.stdout.count("\n") == 1
    document = json.loads(result.stdout)
    assert set(document) == FIELDS
    assert document["version"] == VERSION
    assert isinstance(document["browser_ready"], bool)
    return result.exit_code, document


@pytest.mark.parametrize(
    ("health", "now", "state", "code", "text"),
    [
        ({"last_success": local(1, 4)}, local(2), "up_to_date", 0, "Up to date."),
        ({}, local(1, 3, 10), "pending", 0, "First import pending."),
        ({"last_success": local(1, 4)}, local(4, 3, 5), "pending", 0, "Import pending for"),
        ({"last_success": local(1, 4)}, local(4, 3, 26), "overdue", 1, "Import overdue."),
        (
            {"failure": {"step": "Login", "detail": "Sign-in page shown."}},
            local(2),
            "sign_in_required",
            1,
            "Login required. Sign-in page shown. Run goodreads-export login.",
        ),
        *(
            (
                {"failure": {"step": step, "detail": "Broken."}},
                local(2),
                "failed",
                1,
                f"{step} failed. Broken. Run goodreads-export sync to retry.",
            )
            for step in ("Download", "CSV validation", "Markdown import")
        ),
    ],
)
def test_recorded_states_match_text_report(
    data: Path,
    monkeypatch: pytest.MonkeyPatch,
    health: dict,
    now: float,
    state: str,
    code: int,
    text: str,
) -> None:
    monkeypatch.setattr(scheduled, "time", lambda: now)
    write_record(data, data.parent, **health)
    exit_code, document = run_json()
    assert (exit_code, document["state"]) == (code, state)
    assert document["message"].startswith(text)

    plain = CliRunner().invoke(main, ["status"])
    success = health.get("last_success")
    last = "none" if success is None else scheduled._local_time(success)
    assert plain.exit_code == code
    assert plain.stdout == f"{document['message']}\nLast success: {last}\n"


def test_reports_everything_needed_to_adopt_the_job(data: Path) -> None:
    folder = data.parent / "Книги 📚"
    executable = data.parent / "Программы" / "goodreads-export"
    config = data.parent / "шаблоны"
    settings = scheduled.Schedule(str(folder), "Tue", "18:30", local(1), config=str(config))
    scheduled._save_state(data, scheduled.State(settings, last_success=local(1, 19)))
    write_runner(data, executable)
    before = {path: path.read_bytes() for path in data.iterdir()}

    exit_code, document = run_json()

    assert exit_code == 0
    assert document["folder"] == str(folder)
    assert document["schedule"] == {"weekday": "Tue", "time": "18:30"}
    assert document["templates"] == {"config": str(config), "builtin_name": None}
    assert document["command"] == [str(executable), "sync", "--scheduled"]
    for field, expected in (("last_success", local(1, 19)), ("next_due", local(8, 18, 30))):
        stamp = datetime.fromisoformat(document[field])
        assert stamp.utcoffset() is not None
        assert stamp.timestamp() == expected
    assert {path: path.read_bytes() for path in data.iterdir()} == before


def test_old_record_reports_unknown_values_as_null(data: Path) -> None:
    write_record(data, data.parent)
    _, document = run_json()
    assert document["folder"] == str(data.parent)
    assert document["last_success"] is None
    assert document["templates"] == {"config": None, "builtin_name": None}
    assert document["command"] is None


def test_builtin_template_choice(data: Path) -> None:
    settings = scheduled.Schedule(
        str(data.parent), "Fri", "03:00", local(1), builtin_name="default"
    )
    scheduled._save_state(data, scheduled.State(settings))
    assert run_json()[1]["templates"] == {"config": None, "builtin_name": "default"}


@pytest.mark.parametrize("directory_exists", [True, False])
def test_not_configured(data: Path, directory_exists: bool) -> None:
    if not directory_exists:
        data.rmdir()
    exit_code, document = run_json()
    assert exit_code == 1
    assert document["state"] == "not_configured"
    assert all(
        document[field] is None
        for field in FIELDS - {"version", "state", "message", "browser_ready"}
    )
    assert data.exists() == directory_exists

    plain = CliRunner().invoke(main, ["status"])
    assert (plain.exit_code, plain.stdout) == (1, "")
    assert plain.stderr == (
        "No schedule configured. Run goodreads-export schedule set BOOKS_FOLDER.\n"
    )
    assert document["message"] + "\n" == plain.stderr


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"\xff",
        b"null",
        b"[]",
        b"{}",
        b'{"schedule": {}}',
        b'{"schedule": "x"}',
        b"[" * 100_000,
    ],
)
def test_unreadable_record_still_names_the_program(data: Path, content: bytes) -> None:
    (data / "schedule.json").write_bytes(content)
    executable = data.parent / "goodreads-export"
    write_runner(data, executable)
    exit_code, document = run_json()
    assert exit_code == 1
    assert document["state"] == "unreadable"
    assert document["command"] == [str(executable), "sync", "--scheduled"]
    for field in ("last_success", "next_due", "folder", "schedule", "templates"):
        assert document[field] is None
    assert (data / "schedule.json").read_bytes() == content


def test_unavailable_data_directory(data: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def denied() -> Path:
        raise PermissionError("Access denied")

    monkeypatch.setattr(scheduled, "data_directory", denied)
    exit_code, document = run_json()
    assert (exit_code, document["state"]) == (1, "unreadable")
    assert document["message"] == "Access denied"


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (local(4, 2, 59), local(4)),
        (local(4), local(11)),
        (local(4, 3, 1), local(11)),
        (local(5), local(11)),
    ],
)
def test_next_due_is_always_ahead(tmp_path: Path, now: float, expected: float) -> None:
    settings = scheduled.Schedule(str(tmp_path), "Fri", "03:00", local(1))
    assert settings.next_due(now) == expected


def test_survives_legacy_console_encoding(data: Path) -> None:
    folder = data.parent / "Книги"
    write_record(data, folder)
    result = subprocess.run(
        [sys.executable, "-m", "goodreads_export.main", "status", "--json"],
        env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
        capture_output=True,
        check=False,
    )
    assert json.loads(result.stdout)["folder"] == str(folder)
