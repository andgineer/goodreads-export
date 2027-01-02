"""Exercise scheduler registration without changing the test user's jobs."""

import os
import plistlib
import shlex
import subprocess
import sys
from base64 import b64decode
from pathlib import Path

import pytest

from goodreads_export import automation


@pytest.fixture
def scheduler_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path]:
    """Use paths that require quoting in the native configuration and runners."""
    data = tmp_path / "application data & more"
    log = tmp_path / "log files"
    cli = tmp_path / "my venv" / "goodreads-export"
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(automation, "user_log_path", lambda *_args, **_kwargs: log)
    return data, log, cli


def test_macos_install_update_remove(
    scheduler_paths: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    data, log, cli = scheduler_paths
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(automation, "_launchd_domain", lambda: "gui/123")
    commands: list[list[str]] = []
    registered = False

    def launchctl(args: list[str]) -> subprocess.CompletedProcess[str]:
        nonlocal registered
        commands.append(args)
        match args[1]:
            case "print" if not registered:
                return subprocess.CompletedProcess(args, 113, "", "Could not find service")
            case "bootstrap":
                assert not registered
                registered = True
            case "bootout":
                assert registered
                registered = False
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(automation, "_invoke", launchctl)
    assert automation.install(data, cli) == log
    (plist,) = Path.home().glob("Library/LaunchAgents/*.plist")
    config = plistlib.loads(plist.read_bytes())
    runner = data / "run.sh"
    assert config["StartCalendarInterval"] == {"Weekday": 5, "Hour": 3, "Minute": 0}
    assert config["RunAtLoad"]
    assert config["ProgramArguments"] == ["/bin/bash", str(runner)]
    assert shlex.quote(str(cli)) + " sync --scheduled" in runner.read_text()

    automation.install(data, cli, weekday="Tue", hour=18, minute=30)
    assert list(plist.parent.glob("*.plist")) == [plist]
    assert [args[1] for args in commands] == ["print", "bootstrap", "print", "bootout", "bootstrap"]
    assert plistlib.loads(plist.read_bytes())["StartCalendarInterval"] == {
        "Weekday": 2,
        "Hour": 18,
        "Minute": 30,
    }

    profile = data / "profile"
    profile.mkdir()
    automation.uninstall(data)
    automation.uninstall(data)
    assert not registered
    assert not plist.exists()
    assert not runner.exists()
    assert profile.exists()


@pytest.mark.parametrize("interrupted", [False, True])
def test_macos_failed_reinstall_restores_previous_job(
    scheduler_paths: tuple[Path, Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    interrupted: bool,
) -> None:
    data, _, cli = scheduler_paths
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(automation, "_launchd_domain", lambda: "gui/123")
    registered = False
    load_count = 0

    def launchctl(args: list[str]) -> subprocess.CompletedProcess[str]:
        nonlocal registered, load_count
        if args[1] == "print" and not registered:
            return subprocess.CompletedProcess(args, 113, "", "Could not find service")
        if args[1] == "bootout":
            registered = False
        if args[1] == "bootstrap":
            load_count += 1
            if load_count == 2:
                if interrupted:
                    raise KeyboardInterrupt
                return subprocess.CompletedProcess(args, 1, "", "Registration rejected")
            registered = True
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(automation, "_invoke", launchctl)
    automation.install(data, cli)
    (plist,) = Path.home().glob("Library/LaunchAgents/*.plist")
    original = plist.read_bytes()
    runner = data / "run.sh"
    old_runner = runner.read_bytes()
    expected = KeyboardInterrupt if interrupted else RuntimeError
    with pytest.raises(expected):
        automation.install(data, cli.with_name("other-launcher"), weekday="Sun")
    assert plist.read_bytes() == original
    assert runner.read_bytes() == old_runner
    assert registered
    assert load_count == 3


def test_linux_install_update_remove(
    scheduler_paths: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    data, log, cli = scheduler_paths
    data = data.with_name("test\u0020%h\u0020$HOME")
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(automation.shutil, "which", lambda _: "/usr/bin/systemctl")
    config = Path.home() / "my config"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    commands: list[list[str]] = []

    def systemctl(args: list[str]) -> subprocess.CompletedProcess[str]:
        commands.append(args)
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(automation, "_invoke", systemctl)
    assert automation.install(data, cli) == log
    units = config / "systemd" / "user"
    timer = units / "goodreads-export.timer"
    service = units / "goodreads-export.service"
    runner = data / "run.sh"
    assert "OnCalendar=Fri *-*-* 03:00:00" in timer.read_text()
    assert "Persistent=true" in timer.read_text()
    escaped_runner = str(runner).replace("\\", "\\\\").replace("%", "%%")
    assert f'ExecStart=:/bin/bash "{escaped_runner}"' in service.read_text()
    assert shlex.quote(str(cli)) + " sync --scheduled" in runner.read_text()

    automation.install(data, cli, weekday="Tue", hour=18, minute=30)
    assert set(units.iterdir()) == {service, timer}
    assert "OnCalendar=Tue *-*-* 18:30:00" in timer.read_text()
    assert commands.count(["/usr/bin/systemctl", "--user", "restart", timer.name]) == 2

    automation.uninstall(data)
    automation.uninstall(data)
    assert not list(units.iterdir())
    assert not runner.exists()
    assert ["/usr/bin/systemctl", "--user", "disable", "--now", timer.name] in commands


def test_linux_install_requires_systemd(
    scheduler_paths: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    data, _, cli = scheduler_paths
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(automation.shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError, match="systemctl"):
        automation.install(data, cli)
    assert not data.exists()


def test_windows_install_update_remove(
    scheduler_paths: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    data, log, cli = scheduler_paths
    data = data.with_name("user's %temp% data")
    cli = cli.with_name("goodreads-export.exe")
    monkeypatch.setattr(sys, "platform", "win32")
    commands: list[str] = []

    def powershell(args: list[str]) -> subprocess.CompletedProcess[str]:
        assert args[-2] == "-EncodedCommand"
        commands.append(b64decode(args[-1]).decode("utf-16le"))
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(automation, "_invoke", powershell)
    assert automation.install(data, cli) == log
    runner = data / "run.ps1"
    assert f"Get-Item -LiteralPath '{cli}'" in runner.read_text(encoding="utf-8-sig")
    assert "& $Executable.FullName sync --scheduled" in runner.read_text(encoding="utf-8-sig")
    assert "-Weekly -DaysOfWeek Friday" in commands[0]
    assert "AddHours(3).AddMinutes(0)" in commands[0]
    assert "StartWhenAvailable" in commands[0]
    assert "-LogonType Interactive" in commands[0]
    assert "-AtLogOn -User $Identity.Name" in commands[0]
    action = next(line for line in commands[0].splitlines() if "New-ScheduledTaskAction" in line)
    encoded = action.split("-EncodedCommand ")[1].strip("'")
    assert str(runner).replace("'", "''") in b64decode(encoded).decode("utf-16le")

    automation.install(data, cli, weekday="Tue", hour=18, minute=30)
    assert list(data.iterdir()) == [runner]
    assert "-Weekly -DaysOfWeek Tuesday" in commands[1]
    assert "AddHours(18).AddMinutes(30)" in commands[1]
    assert "-Force" in commands[1]
    assert "$Task = 'goodreads-export-weekly-' + $Identity.User.Value" in commands[1]

    automation.uninstall(data)
    assert "Unregister-ScheduledTask" in commands[2]
    assert not runner.exists()


def test_explicit_venv_resolves_current_interpreter_launcher(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    windows = sys.platform == "win32"
    bin_dir = tmp_path / "A virtual environment" / ("Scripts" if windows else "bin")
    bin_dir.mkdir(parents=True)
    monkeypatch.setattr(sys, "executable", str(bin_dir / ("python.exe" if windows else "python")))
    executable = bin_dir / ("goodreads-export.exe" if windows else "goodreads-export")
    executable.touch()
    executable.chmod(0o700)
    assert automation.resolve_executable(use_venv=True) == executable
    executable.unlink()
    with pytest.raises(RuntimeError, match="current environment"):
        automation.resolve_executable(use_venv=True)


@pytest.mark.parametrize(
    ("platform", "filename", "invoked_as"),
    [
        ("linux", "goodreads-export", "goodreads-export"),
        ("win32", "goodreads-export.exe", "goodreads-export.exe"),
        ("win32", "goodreads-export.exe", "goodreads-export"),
    ],
)
@pytest.mark.parametrize("other_on_path", [True, False])
def test_invoked_launcher_wins_over_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    platform: str,
    filename: str,
    invoked_as: str,
    other_on_path: bool,
) -> None:
    executable = tmp_path / "plugin copy" / filename
    executable.parent.mkdir()
    executable.touch()
    other = str(tmp_path / "other" / filename) if other_on_path else None
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr(sys, "argv", [str(executable.with_name(invoked_as)), "schedule", "set"])
    monkeypatch.setattr(
        automation.shutil, "which", lambda name: name if Path(name).is_file() else other
    )
    assert automation.resolve_executable() == executable


@pytest.mark.skipif(os.name == "nt", reason="Requires Bash")
def test_unix_runner_passes_state_and_propagates_exit(
    scheduler_paths: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    data, log, cli = scheduler_paths
    monkeypatch.setattr(
        automation, "_invoke", lambda args: subprocess.CompletedProcess(args, 0, "", "")
    )
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(automation, "_launchd_domain", lambda: "gui/123")
    cli = cli.with_name("goodreads-export's $(unexpected)")
    cli.parent.mkdir()
    cli.write_text('#!/bin/bash\nprintf "%s\\n" "$GOODREADS_EXPORT_DATA_DIR" "$@"\nexit 7\n')
    cli.chmod(0o700)
    automation.install(data, cli)
    result = subprocess.run(["/bin/bash", str(data / "run.sh")], check=False)
    assert result.returncode == 7
    (log_file,) = log.glob("goodreads-export-*.log")
    assert f"{data}\nsync\n--scheduled\n" in log_file.read_text()
    assert "RESULT: exit 7" in log_file.read_text()


@pytest.mark.parametrize("platform", ["darwin", "linux", "win32"])
def test_installed_command_reads_back_the_job(
    scheduler_paths: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    data, _, cli = scheduler_paths
    cli = cli.with_name("Андрей's ‘my’ $HOME %d goodreads-export")
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr(automation, "_launchd_domain", lambda: "gui/123")
    monkeypatch.setattr(automation.shutil, "which", lambda _: "/usr/bin/systemctl")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(Path.home() / "config"))
    monkeypatch.setattr(
        automation, "_invoke", lambda args: subprocess.CompletedProcess(args, 0, "", "")
    )
    assert automation.installed_command(data) is None
    automation.install(data, cli)
    assert automation.installed_command(data) == [str(cli), "sync", "--scheduled"]

    runner = automation._runner(data)
    for content in (b"", b"echo edited by hand\n", b"\xff"):
        runner.write_bytes(content)
        assert automation.installed_command(data) is None


def test_installed_command_on_unsupported_platform(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "platform", "sunos5")
    assert automation.installed_command(tmp_path) is None
