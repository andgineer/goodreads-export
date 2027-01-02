"""Manage the per-user native schedule for Goodreads imports."""

from __future__ import annotations

import os
import plistlib
import re
import shlex
import shutil
import subprocess
import sys
from base64 import b64encode
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import time
from importlib.resources import files
from pathlib import Path
from tempfile import NamedTemporaryFile

from platformdirs import user_log_path

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_WINDOWS_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_LAUNCH_AGENT = "com.goodreads-export.weekly"
_SYSTEMD_UNIT = "goodreads-export"
_WINDOWS_TASK = "goodreads-export-weekly"
_APP_NAME = "goodreads-export"
_RUN_ARGUMENTS = ("sync", "--scheduled")
_UNIX_RUN = re.compile(r"\n  result=0\n  (.+) sync --scheduled \|\| result=\$\?\n", re.DOTALL)
_WINDOWS_RUN = re.compile(
    r"\$Executable = Get-Item -LiteralPath '([^\n]+)'\n.*"
    r"& \$Executable\.FullName sync --scheduled ",
    re.DOTALL,
)


def resolve_executable(use_venv: bool = False) -> Path:
    """Find the same CLI installation, or the launcher beside the current interpreter."""
    filename = f"{_APP_NAME}.exe" if sys.platform == "win32" else _APP_NAME
    if use_venv:
        candidate = Path(sys.executable).with_name(filename)
        if shutil.which(str(candidate)):
            return candidate.absolute()
        raise RuntimeError(
            f"Install goodreads-export in the current environment ({candidate.parent}).",
        )

    invoked = Path(sys.argv[0]).absolute()
    # Generated Windows launchers strip the .exe suffix from argv[0].
    if sys.platform == "win32" and invoked.name.lower() == _APP_NAME:
        invoked = invoked.with_name(filename)
    if invoked.name.lower() == filename and shutil.which(str(invoked)):
        return invoked
    installed = shutil.which(filename)
    if installed:
        return Path(installed).absolute()
    raise RuntimeError("Install goodreads-export as a console script before setting a schedule.")


def install(
    data_dir: Path,
    executable: Path,
    *,
    weekday: str = "Fri",
    hour: int = 3,
    minute: int = 0,
) -> Path:
    """Register or update the weekly job and return the directory containing its logs."""
    day = WEEKDAYS.index(weekday)
    run_time = time(hour, minute)
    data_dir = data_dir.absolute()
    log_dir = user_log_path(_APP_NAME, appauthor=False).absolute()
    log_dir.mkdir(parents=True, exist_ok=True)
    runner = _runner(data_dir)
    content = _runner_content(runner, executable.absolute(), data_dir, log_dir)

    if sys.platform == "darwin":
        _install_macos(runner, content, day, run_time, log_dir)
    elif sys.platform.startswith("linux"):
        _install_linux(runner, content, weekday, run_time)
    else:
        _install_windows(runner, content, _WINDOWS_DAYS[day], run_time)
    return log_dir


def uninstall(data_dir: Path) -> None:
    """Unregister the job and remove the runner while preserving user data."""
    runner = _runner(data_dir.absolute())
    if sys.platform == "darwin":
        _uninstall_macos()
    elif sys.platform.startswith("linux"):
        _uninstall_linux()
    else:
        _uninstall_windows()
    runner.unlink(missing_ok=True)


def installed_command(data_dir: Path) -> list[str] | None:
    """Return the program and arguments the job runs, or None when they cannot be determined."""
    try:
        runner = _runner(data_dir)
        windows = runner.suffix == ".ps1"
        content = runner.read_bytes().decode("utf-8-sig" if windows else "utf-8")
        found = (_WINDOWS_RUN if windows else _UNIX_RUN).search(content)
        if found is None:
            return None
        if windows:
            executable = re.sub(r"(['‘’‚‛])\1", r"\1", found[1])
        else:
            (executable,) = shlex.split(found[1])
    except (OSError, RuntimeError, ValueError):
        return None
    return [executable, *_RUN_ARGUMENTS]


def _runner(data_dir: Path) -> Path:
    if sys.platform == "win32":
        return data_dir / "run.ps1"
    if sys.platform.startswith("linux") or sys.platform == "darwin":
        return data_dir / "run.sh"
    raise RuntimeError(f"Unsupported platform {sys.platform}.")


def _powershell_quote(value: str) -> str:
    # PowerShell also treats curly quotation marks as delimiters.
    return "'" + re.sub("['‘’‚‛]", lambda match: match[0] * 2, value) + "'"


def _runner_content(runner: Path, executable: Path, data_dir: Path, log_dir: Path) -> bytes:
    windows = runner.suffix == ".ps1"
    quote = _powershell_quote if windows else shlex.quote
    values = {
        "DATA_DIR": quote(str(data_dir)),
        "EXECUTABLE": quote(str(executable)),
        "LOG_DIR": quote(str(log_dir)),
    }
    template = "windows_run.ps1" if windows else "unix_run.sh"
    script = files("goodreads_export.scripts").joinpath(template).read_text(encoding="utf-8")
    rendered = re.sub(r"\{\{([A-Z_]+)\}\}", lambda match: values[match[1]], script)
    return rendered.encode("utf-8-sig" if windows else "utf-8")


def _write_file(path: Path, content: bytes, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temp_path = Path(temporary.name)
    try:
        temp_path.write_bytes(content)
        temp_path.chmod(mode)
        temp_path.replace(path)
    finally:
        temp_path.unlink(missing_ok=True)


@contextmanager
def _restore_files_on_error(*paths: Path) -> Iterator[None]:
    previous = [(path, path.read_bytes(), path.stat().st_mode) for path in paths if path.exists()]
    original_paths = {path for path, _, _ in previous}
    try:
        yield
    except (OSError, RuntimeError, KeyboardInterrupt) as exc:
        for path, content, mode in previous:
            try:
                _write_file(path, content, mode)
            except OSError as restore_error:
                exc.add_note(f"Could not restore {path}: {restore_error}")
        for path in set(paths) - original_paths:
            try:
                path.unlink(missing_ok=True)
            except OSError as cleanup_error:
                exc.add_note(f"Could not remove {path}: {cleanup_error}")
        raise


def _invoke(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        args,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )


def _check(result: subprocess.CompletedProcess[str], action: str) -> None:
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}"
        raise RuntimeError(f"{action} failed. {detail}")


def _rollback(exc: BaseException, callback: Callable[[], None]) -> None:
    try:
        callback()
    except (OSError, RuntimeError) as rollback_error:
        exc.add_note(f"Could not restore the previous job: {rollback_error}")


def _launchd_plist() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{_LAUNCH_AGENT}.plist"


def _launchd_domain() -> str:
    return f"gui/{os.getuid()}"


def _launchd(*args: str) -> subprocess.CompletedProcess[str]:
    return _invoke(["/bin/launchctl", *args])


def _launchd_loaded(domain: str) -> bool:
    result = _launchd("print", f"{domain}/{_LAUNCH_AGENT}")
    if result.returncode and "Could not find service" in result.stderr:
        return False
    _check(result, "Checking LaunchAgent")
    return True


def _bootstrap(domain: str, plist: Path) -> None:
    _check(_launchd("bootstrap", domain, str(plist)), "Installing LaunchAgent")


def _install_macos(runner: Path, content: bytes, day: int, run_time: time, log_dir: Path) -> None:
    plist = _launchd_plist()
    domain = _launchd_domain()
    loaded = _launchd_loaded(domain)
    plist_content = plistlib.dumps(
        {
            "Label": _LAUNCH_AGENT,
            "ProgramArguments": ["/bin/bash", str(runner)],
            "StartCalendarInterval": {
                "Weekday": (day + 1) % len(WEEKDAYS),
                "Hour": run_time.hour,
                "Minute": run_time.minute,
            },
            "RunAtLoad": True,
            "StandardOutPath": str(log_dir / "launchd.out.log"),
            "StandardErrorPath": str(log_dir / "launchd.err.log"),
        },
    )

    stopped = False
    try:
        with _restore_files_on_error(runner, plist):
            if loaded:
                _check(_launchd("bootout", f"{domain}/{_LAUNCH_AGENT}"), "Stopping LaunchAgent")
                stopped = True
            _write_file(runner, content, 0o700)
            _write_file(plist, plist_content)
            _bootstrap(domain, plist)
    except (OSError, RuntimeError, KeyboardInterrupt) as exc:
        if stopped:
            _rollback(exc, lambda: _bootstrap(domain, plist))
        raise


def _uninstall_macos() -> None:
    plist = _launchd_plist()
    domain = _launchd_domain()
    if _launchd_loaded(domain):
        _check(_launchd("bootout", f"{domain}/{_LAUNCH_AGENT}"), "Removing LaunchAgent")
    plist.unlink(missing_ok=True)


def _systemd_paths() -> tuple[Path, Path]:
    env_dir = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    config_dir = env_dir if env_dir.is_absolute() else Path.home() / ".config"
    unit_dir = config_dir / "systemd" / "user"
    return unit_dir / f"{_SYSTEMD_UNIT}.service", unit_dir / f"{_SYSTEMD_UNIT}.timer"


def _systemctl(*args: str) -> None:
    systemctl = shutil.which("systemctl")
    if not systemctl:
        raise RuntimeError(
            "systemctl was not found. Linux scheduling requires a systemd user session.",
        )
    _check(_invoke([systemctl, "--user", *args]), f"systemctl --user {args[0]}")


def _systemd_argument(value: Path) -> str:
    # Percent signs are still expanded as systemd specifiers with the ExecStart colon prefix.
    escapes: dict[str, str | int | None] = {
        "%": "%%",
        "\\": "\\\\",
        '"': '\\"',
        "\n": "\\n",
        "\r": "\\r",
        "\t": "\\t",
    }
    escaped = str(value).translate(str.maketrans(escapes))
    return f'"{escaped}"'


def _install_linux(runner: Path, content: bytes, weekday: str, run_time: time) -> None:
    service, timer = _systemd_paths()
    had_timer = timer.exists()
    _systemctl("show-environment")
    timer_content = f"""\
[Unit]
Description=Import Goodreads library weekly

[Timer]
OnCalendar={weekday} *-*-* {run_time:%H:%M}:00
Persistent=true

[Install]
WantedBy=timers.target
"""
    service_content = f"""\
[Unit]
Description=Import Goodreads library

[Service]
Type=oneshot
ExecStart=:/bin/bash {_systemd_argument(runner)}
"""

    try:
        with _restore_files_on_error(runner, service, timer):
            _write_file(runner, content, 0o700)
            _write_file(service, service_content.encode())
            _write_file(timer, timer_content.encode())
            _systemctl("daemon-reload")
            _systemctl("enable", timer.name)
            _systemctl("restart", timer.name)
    except (OSError, RuntimeError, KeyboardInterrupt) as exc:
        _rollback(exc, lambda: _restore_systemd(timer, had_timer))
        raise


def _restore_systemd(timer: Path, had_timer: bool) -> None:
    if not had_timer:
        _systemctl("disable", "--now", timer.name)
    _systemctl("daemon-reload")
    if had_timer:
        _systemctl("restart", timer.name)


def _uninstall_linux() -> None:
    service, timer = _systemd_paths()
    if not (service.exists() or timer.exists()):
        return
    if timer.exists():
        _systemctl("disable", "--now", timer.name)
    if service.exists():
        _systemctl("stop", service.name)
    for path in (service, timer):
        path.unlink(missing_ok=True)
    _systemctl("daemon-reload")


def _powershell(script: str, action: str) -> None:
    system_root = Path(os.environ.get("SYSTEMROOT", r"C:\Windows"))
    exe = system_root / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    command = _encode_powershell(script)
    _check(_invoke([str(exe), "-NoProfile", "-NonInteractive", "-EncodedCommand", command]), action)


def _encode_powershell(script: str) -> str:
    return b64encode(script.encode("utf-16le")).decode("ascii")


_WINDOWS_IDENTITY = f"""\
$ErrorActionPreference = 'Stop'
$Identity = [System.Security.Principal.WindowsIdentity]::GetCurrent()
$Task = '{_WINDOWS_TASK}-' + $Identity.User.Value
"""


def _install_windows(runner: Path, content: bytes, weekday: str, run_time: time) -> None:
    # The task engine can expand percent-delimited environment variables in literal arguments.
    encoded = _encode_powershell(
        f"$ErrorActionPreference = 'Stop'; & {_powershell_quote(str(runner))}; exit $LASTEXITCODE",
    )
    arguments = (
        "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass "
        f"-EncodedCommand {encoded}"
    )
    script = (
        _WINDOWS_IDENTITY
        + f"""\
$Exe = Join-Path $PSHOME 'powershell.exe'
$Action = New-ScheduledTaskAction -Execute $Exe -Argument '{arguments}'
$At = [DateTime]::Today.AddHours({run_time.hour}).AddMinutes({run_time.minute})
$Weekly = New-ScheduledTaskTrigger -Weekly -DaysOfWeek {weekday} -At $At
# Task Scheduler requires an end boundary for deferred runs of this trigger.
$Weekly.EndBoundary = '9998-12-31T23:59:59'
$Logon = New-ScheduledTaskTrigger -AtLogOn -User $Identity.Name
$Principal = New-ScheduledTaskPrincipal -UserId $Identity.Name -LogonType Interactive
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $Task -Action $Action -Trigger @($Weekly, $Logon) `
    -Principal $Principal -Settings $Settings -Force | Out-Null
"""
    )
    with _restore_files_on_error(runner):
        _write_file(runner, content)
        _powershell(script, "Installing scheduled task")


def _uninstall_windows() -> None:
    script = (
        _WINDOWS_IDENTITY
        + """\
$Job = Get-ScheduledTask | Where-Object { $_.TaskPath -eq '\\' -and $_.TaskName -eq $Task }
if ($Job) {
    if ($Job.State -eq 'Running') { Stop-ScheduledTask -InputObject $Job }
    Unregister-ScheduledTask -InputObject $Job -Confirm:$false
}
"""
    )
    _powershell(script, "Removing scheduled task")
