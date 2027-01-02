"""Coordinate scheduled imports and persist per-user health."""

import json
import math
import os
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import time
from typing import Any, Literal

from filelock import FileLock, Timeout
from platformdirs import user_data_dir

from goodreads_export import automation, browser
from goodreads_export.goodreads_book import GoodreadsBooks
from goodreads_export.version import VERSION

WEEKDAYS = automation.WEEKDAYS
DEFAULT_WEEKDAY = "Fri"
DEFAULT_TIME = "03:00"
# A scheduled run can wait behind an interactive login and its import.
SCHEDULED_LOCK_WAIT = 15 * 60
RUN_WINDOW = 25 * 60
LOGIN_COMMAND = "goodreads-export login"
SYNC_COMMAND = "goodreads-export sync"
SET_COMMAND = "goodreads-export schedule set BOOKS_FOLDER"
Health = Literal["up_to_date", "pending", "overdue", "sign_in_required", "failed"]


class ScheduleError(RuntimeError):
    """An actionable scheduling or synchronization error."""


class ScheduleMissingError(ScheduleError):
    """No schedule has been set."""


@dataclass(frozen=True)
class Schedule:
    """Schedule and import settings."""

    target: str
    weekday: str
    local_time: str
    configured_at: float
    config: str | None = None
    builtin_name: str | None = None

    def __post_init__(self) -> None:
        """Validate schedule settings on setup and when reading local state."""
        valid_time = datetime.strptime(self.local_time, "%H:%M").strftime("%H:%M")
        if valid_time != self.local_time or self.weekday not in WEEKDAYS:
            raise ValueError("Expected a weekday and a 24-hour time in HH:MM format.")
        if not Path(self.target).is_absolute() or (
            self.config is not None and not Path(self.config).is_absolute()
        ):
            raise ValueError("The books and configuration paths must be absolute.")
        if self.config is not None and self.builtin_name is not None:
            raise ValueError("Choose one of --config and --builtin-name.")
        if self.builtin_name is not None and not isinstance(self.builtin_name, str):
            raise ValueError("Invalid built-in template name.")
        _validate_timestamp(self.configured_at)

    def _latest(self, now: float) -> datetime:
        local_now = datetime.fromtimestamp(now)
        start = local_now - timedelta(days=(local_now.weekday() - WEEKDAYS.index(self.weekday)) % 7)
        hour, minute = map(int, self.local_time.split(":"))
        occurrence = start.replace(hour=hour, minute=minute, second=0, microsecond=0, fold=0)
        if occurrence.timestamp() > now:
            occurrence -= timedelta(weeks=1)
        return occurrence

    def due(self, now: float) -> float:
        """Return the most recent weekly occurrence in machine-local time."""
        # Convert after doing calendar arithmetic so a DST change does not shift the wall time.
        return self._latest(now).timestamp()

    def next_due(self, now: float) -> float:
        """Return the first weekly occurrence after the given instant."""
        return (self._latest(now) + timedelta(weeks=1)).timestamp()


@dataclass
class Failure:
    """Latest unresolved problem."""

    step: str
    detail: str

    def message(self) -> str:
        """Describe the problem and recovery command."""
        if self.step == "Login":
            return f"Login required. {self.detail} Run {LOGIN_COMMAND}."
        return f"{self.step} failed. {self.detail} Run {SYNC_COMMAND} to retry."


@dataclass
class State:
    """Schedule and health for a single target."""

    schedule: Schedule
    last_attempt: float | None = None
    last_success: float | None = None
    failure: Failure | None = None
    last_scheduled_due: float | None = None
    login_alert_sent: bool | None = None


ApplyExport = Callable[[Schedule, GoodreadsBooks], None]


def _validate_timestamp(value: float) -> None:
    if type(value) not in {int, float} or not math.isfinite(value):
        raise ValueError("Invalid timestamp.")
    datetime.fromtimestamp(value).astimezone()


def data_directory() -> Path:
    """Return the directory shared by the CLI and native job."""
    value = os.environ.get("GOODREADS_EXPORT_DATA_DIR")
    return Path(value or user_data_dir("goodreads-export", appauthor=False)).resolve()


def read_state(directory: Path) -> State:
    """Read schedule and health without modifying local files."""
    try:
        payload = json.loads((directory / "schedule.json").read_text(encoding="utf-8"))
        payload["schedule"] = Schedule(**payload["schedule"])
        if payload.get("failure") is not None:
            failure = Failure(**payload["failure"])
            if failure.step not in {
                "Login",
                "Download",
                "CSV validation",
                "Markdown import",
            } or not isinstance(failure.detail, str):
                raise ValueError("Invalid failure record.")
            payload["failure"] = failure
        state = State(**payload)
        if state.login_alert_sent is not None and not isinstance(state.login_alert_sent, bool):
            raise ValueError("Invalid desktop alert state.")
        for stamp in (state.last_attempt, state.last_success, state.last_scheduled_due):
            if stamp is not None:
                _validate_timestamp(stamp)
        return state
    except FileNotFoundError as exc:
        raise ScheduleMissingError(f"No schedule configured. Run {SET_COMMAND}.") from exc
    except (OSError, TypeError, ValueError, KeyError, OverflowError) as exc:
        raise ScheduleError(f"Cannot read the schedule. Reinstall it with {SET_COMMAND}.") from exc


def _write_state(path: Path, content: bytes) -> None:
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _save_state(directory: Path, state: State) -> None:
    content = (json.dumps(asdict(state)) + "\n").encode("utf-8")
    _write_state(directory / "schedule.json", content)


@contextmanager
def _exclusive(directory: Path, *, wait: float = 0) -> Iterator[None]:
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        with FileLock(str(directory / "import.lock"), timeout=wait):
            yield
    except Timeout as exc:
        raise ScheduleError("Another Goodreads import or login is in progress.") from exc


def _notify(directory: Path, state: State) -> None:
    if state.login_alert_sent is False and browser.notify_login_required():
        state.login_alert_sent = True
        _save_state(directory, state)


def _fail(directory: Path, state: State, step: str, error: Exception) -> ScheduleError:
    if step == "Login" and state.login_alert_sent is None:
        state.login_alert_sent = False
    state.failure = Failure(step, str(error))
    _save_state(directory, state)
    _notify(directory, state)
    return ScheduleError(state.failure.message())


def _import(
    directory: Path,
    state: State,
    apply: ApplyExport,
    *,
    mode: Literal["sync", "setup", "login"] = "sync",
    due: float | None = None,
) -> None:
    state.last_attempt = time()
    _save_state(directory, state)
    step = "Download"
    try:
        if mode == "login":
            browser.ensure_authenticated(directory / "profile", interactive=True)
            state.login_alert_sent = None
        with tempfile.TemporaryDirectory(prefix="goodreads-export-") as temporary:
            csv_path = Path(temporary) / "export.csv"
            browser.download_export(
                directory / "profile",
                csv_path,
                visible_fallback=mode != "sync",
                retry_opening=mode == "sync" and due is not None,
            )
            state.login_alert_sent = None
            step = "CSV validation"
            books = GoodreadsBooks(str(csv_path))
            step = "Markdown import"
            apply(state.schedule, books)
    except browser.LoginRequired as exc:
        if due is not None:
            state.last_scheduled_due = due
        raise _fail(directory, state, "Login", exc) from exc
    except Exception as exc:
        if due is not None:
            state.last_scheduled_due = due
        raise _fail(directory, state, step, exc) from exc

    state.last_success = time()
    state.failure = None
    _save_state(directory, state)


def set_schedule(schedule: Schedule, apply: ApplyExport, *, use_venv: bool) -> Path:
    """Verify access, replace the native job and run the initial import."""
    directory = data_directory()
    profile = directory / "profile"
    if profile.resolve().is_relative_to(Path(schedule.target)):
        raise ScheduleError("Choose a books folder that does not contain the browser profile.")
    with _exclusive(directory):
        executable = automation.resolve_executable(use_venv=use_venv)
        try:
            previous = read_state(directory)
        except ScheduleError:
            previous = None
        try:
            browser.ensure_authenticated(profile, interactive=True)
        except browser.LoginRequired as exc:
            if previous is not None:
                previous.last_attempt = time()
                raise _fail(directory, previous, "Login", exc) from exc
            raise
        return _install_schedule(directory, schedule, previous, executable, apply)


def _install_schedule(
    directory: Path,
    schedule: Schedule,
    previous: State | None,
    executable: Path,
    apply: ApplyExport,
) -> Path:
    state = State(replace(schedule, configured_at=time()))
    if previous is not None and previous.schedule.target == schedule.target:
        state.last_success = previous.last_success

    path = directory / "schedule.json"
    try:
        old_content = path.read_bytes()
    except FileNotFoundError:
        old_content = None
    _save_state(directory, state)
    hour, minute = map(int, schedule.local_time.split(":"))
    try:
        log_dir = automation.install(
            directory,
            executable,
            weekday=schedule.weekday,
            hour=hour,
            minute=minute,
        )
    except (OSError, RuntimeError, KeyboardInterrupt):
        if old_content is None:
            path.unlink(missing_ok=True)
        else:
            _write_state(path, old_content)
        raise
    _import(directory, state, apply, mode="setup", due=schedule.due(time()))
    return log_dir


def delete_schedule() -> None:
    """Remove the native job and active schedule."""
    directory = data_directory()
    with _exclusive(directory):
        automation.uninstall(directory)
        (directory / "schedule.json").unlink(missing_ok=True)


def sync(apply: ApplyExport, *, scheduled: bool = False, interactive: bool = False) -> None:
    """Run the saved import, with native triggers catching up only once per occurrence."""
    directory = data_directory()
    with _exclusive(directory, wait=SCHEDULED_LOCK_WAIT if scheduled else 0):
        state = read_state(directory)
        due = state.schedule.due(time()) if scheduled else None
        if due is not None and any(
            stamp is not None and stamp >= due
            for stamp in (
                state.last_success,
                state.last_scheduled_due,
            )
        ):
            _notify(directory, state)
            return
        _import(directory, state, apply, mode="login" if interactive else "sync", due=due)


def _local_time(stamp: float) -> str:
    return datetime.fromtimestamp(stamp).astimezone().strftime("%Y-%m-%d %H:%M %Z")


def _assess(state: State, now: float) -> tuple[Health, str]:
    if state.failure is not None:
        return (
            "sign_in_required" if state.failure.step == "Login" else "failed",
            state.failure.message(),
        )
    success = state.last_success
    due = max(state.schedule.due(now), state.schedule.configured_at)
    if success is not None and success >= due:
        return "up_to_date", "Up to date."
    overdue = max(state.schedule.due(now - RUN_WINDOW), state.schedule.configured_at)
    if now >= overdue + RUN_WINDOW and (success is None or success < overdue):
        return (
            "overdue",
            f"Import overdue. Expected {_local_time(overdue)}. Run {SYNC_COMMAND}.",
        )
    if success is None:
        return "pending", "First import pending."
    return "pending", f"Import pending for {_local_time(due)}."


def _exit_code(status: str) -> int:
    return 0 if status in {"up_to_date", "pending"} else 1


def health(state: State, now: float | None = None) -> tuple[int, str]:
    """Summarize health at the given instant and return the monitor exit code."""
    status, message = _assess(state, time() if now is None else now)
    success = state.last_success
    last_success = "none" if success is None else _local_time(success)
    return _exit_code(status), f"{message}\nLast success: {last_success}"


def _iso_time(stamp: float) -> str:
    return datetime.fromtimestamp(stamp, UTC).astimezone().isoformat(timespec="seconds")


def status_document() -> tuple[int, dict[str, Any]]:
    """Describe the schedule, its health and the installed job for other programs."""
    now = time()
    status: str
    command = None
    state = None
    try:
        directory = data_directory()
        command = automation.installed_command(directory)
        state = read_state(directory)
        status, message = _assess(state, now)
    except ScheduleMissingError as exc:
        status, message = "not_configured", str(exc)
    except (OSError, RuntimeError) as exc:
        status, message = "unreadable", str(exc)

    document: dict[str, Any] = {
        "version": VERSION,
        "browser_ready": browser.chromium_ready(),
        "state": status,
        "message": message,
        "last_success": None,
        "next_due": None,
        "folder": None,
        "schedule": None,
        "templates": None,
        "command": command,
    }
    if state is not None:
        settings = state.schedule
        if state.last_success is not None:
            document["last_success"] = _iso_time(state.last_success)
        document["next_due"] = _iso_time(settings.next_due(now))
        document["folder"] = settings.target
        document["schedule"] = {"weekday": settings.weekday, "time": settings.local_time}
        document["templates"] = {"config": settings.config, "builtin_name": settings.builtin_name}
    return _exit_code(status), document
