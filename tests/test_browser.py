"""Exercise the Goodreads generation and authentication states without a real account."""

import asyncio
import subprocess
import sys
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from goodreads_export import browser


@pytest.fixture
def chromium(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    context = SimpleNamespace(pages=[Mock()], set_default_timeout=Mock(), close=AsyncMock())
    engine = SimpleNamespace(
        executable_path=str(tmp_path / "chromium"),
        launch_persistent_context=AsyncMock(return_value=context),
    )

    @asynccontextmanager
    async def playwright():
        yield SimpleNamespace(chromium=engine)

    monkeypatch.setattr(browser, "async_playwright", playwright)
    monkeypatch.setattr(browser, "_use_chrome_user_agent", AsyncMock())
    monkeypatch.setattr(browser, "_open_export_page", AsyncMock())
    monkeypatch.setattr(browser, "_verify_export_page", AsyncMock())
    return engine


def test_first_login_installs_chromium_once(
    chromium: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    executable = Path(chromium.executable_path)
    install = Mock(side_effect=lambda *_, **__: executable.touch())
    monkeypatch.setattr(browser.subprocess, "run", install)

    browser.ensure_authenticated(tmp_path / "profile", interactive=True)
    browser.ensure_authenticated(tmp_path / "profile", interactive=True)

    install.assert_called_once_with(
        [sys.executable, "-m", "playwright", "install", "--no-shell", "chromium"],
        check=True,
        timeout=browser.INSTALL_TIMEOUT_SECONDS,
    )
    assert chromium.launch_persistent_context.await_count == 2


@pytest.mark.parametrize(
    "failure",
    [subprocess.CalledProcessError(1, "install"), subprocess.TimeoutExpired("install", 1)],
)
def test_failed_install_stops_before_login(
    chromium: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, failure: Exception
) -> None:
    monkeypatch.setattr(browser.subprocess, "run", Mock(side_effect=failure))
    with pytest.raises(browser.BrowserError, match="Could not install Chromium"):
        browser.ensure_authenticated(tmp_path / "profile", interactive=True)
    chromium.launch_persistent_context.assert_not_awaited()


@pytest.mark.parametrize(
    ("label", "machine_time", "expected"),
    [
        ("Your export from 03/08/2025 - 08:52", None, datetime(2025, 3, 8, 8, 52)),
        ("Your export from 01/01/25 - 22:36", None, datetime(2025, 1, 1, 22, 36)),
        (
            "Your export from 03/08/2025 – 08:52",
            "2025-03-08T08:52:01Z",
            datetime(2025, 3, 8, 8, 52, 1, tzinfo=UTC),
        ),
    ],
)
def test_creation_time_variations(label: str, machine_time: str | None, expected: datetime) -> None:
    assert browser._created_at(label, machine_time) == expected


def test_reused_url_must_have_new_creation_time_and_generation() -> None:
    requested = datetime(2026, 12, 11, 3, 0, 15, tzinfo=UTC)
    old = browser.ExportLink(
        "/export.csv", "Your export from yesterday", requested - timedelta(days=1)
    )
    new = browser.ExportLink(old.href, "Your export from today", requested + timedelta(seconds=5))
    assert not browser._fresh_export(old, new, generated=False, requested_at=requested)
    assert not browser._fresh_export(old, old, generated=True, requested_at=requested)
    assert browser._fresh_export(old, new, generated=True, requested_at=requested)
    assert not browser._fresh_export(new, new, generated=True, requested_at=requested)


def test_site_outage_is_not_login_expiry() -> None:
    page = SimpleNamespace(
        url=browser.EXPORT_URL,
        goto=AsyncMock(return_value=SimpleNamespace(status=503, ok=False)),
    )
    with pytest.raises(browser.BrowserError, match="503") as error:
        asyncio.run(browser._open_export_page(page))
    assert not isinstance(error.value, browser.LoginRequired)


def test_headless_user_agent_keeps_chrome_version() -> None:
    session = SimpleNamespace(send=AsyncMock())
    context = SimpleNamespace(new_cdp_session=AsyncMock(return_value=session))
    page = SimpleNamespace(evaluate=AsyncMock(return_value="Test HeadlessChrome/160 Safari/537"))

    asyncio.run(browser._use_chrome_user_agent(context, page))

    session.send.assert_awaited_once_with(
        "Network.setUserAgentOverride", {"userAgent": "Test Chrome/160 Safari/537"}
    )


@pytest.mark.parametrize(
    "headless_error", [browser.LoginRequired("Sign in"), browser.ExportForbiddenError("403")]
)
def test_visible_login_uses_same_profile_as_headless_probe(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, headless_error: browser.BrowserError
) -> None:
    profile = tmp_path / "profile"
    calls = []
    page = SimpleNamespace(url=browser.EXPORT_URL, goto=AsyncMock())

    @asynccontextmanager
    async def browser_context(path: Path, *, headless: bool):
        calls.append((path, headless))
        if headless:
            page.goto.side_effect = headless_error
        else:
            page.goto.side_effect = None
            page.goto.return_value = SimpleNamespace(ok=True, status=200)
        yield SimpleNamespace(pages=[page])

    verified = AsyncMock()
    monkeypatch.setattr(browser, "_browser", browser_context)
    monkeypatch.setattr(browser, "_verify_export_page", verified)

    browser.ensure_authenticated(profile, interactive=True)

    assert calls == [(profile, True), (profile, False)]
    verified.assert_awaited_once_with(page)


def test_forbidden_export_retries_visibly_only_for_interactive_import(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    page = SimpleNamespace(
        url=browser.EXPORT_URL,
        goto=AsyncMock(),
    )
    calls = []
    profile = tmp_path / "profile"
    destination = tmp_path / "export.csv"

    @asynccontextmanager
    async def browser_context(path: Path, *, headless: bool):
        calls.append((path, headless))
        page.goto.return_value = SimpleNamespace(ok=not headless, status=403 if headless else 200)
        yield SimpleNamespace(pages=[page])

    request = AsyncMock()
    monkeypatch.setattr(browser, "_browser", browser_context)
    monkeypatch.setattr(browser, "_verify_export_page", AsyncMock())
    monkeypatch.setattr(browser, "_request_export", request)

    with pytest.raises(browser.ExportForbiddenError, match="403.*goodreads-export login"):
        browser.download_export(profile, destination)
    assert calls == [(profile, True)]
    request.assert_not_awaited()

    browser.download_export(profile, destination, visible_fallback=True)
    assert calls == [(profile, True), (profile, True), (profile, False)]
    request.assert_awaited_once_with(page, destination)


def test_auth_expiry_detected_during_preexisting_generation() -> None:
    page = SimpleNamespace(url="https://www.goodreads.com/user/new")
    with pytest.raises(browser.LoginRequired):
        asyncio.run(browser._export_ready(page, Mock()))


def test_preexisting_export_is_resolved_before_requesting_and_downloading(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    button = SimpleNamespace(click=AsyncMock())
    link = SimpleNamespace(click=AsyncMock())
    download = SimpleNamespace(save_as=AsyncMock())

    @asynccontextmanager
    async def expect_download(*, timeout: int):
        assert timeout == 0
        yield SimpleNamespace(value=asyncio.sleep(0, result=download))

    page = SimpleNamespace(
        get_by_role=Mock(return_value=SimpleNamespace(first=link)),
        expect_download=expect_download,
    )
    old = browser.ExportLink("/export.csv", "Your export from old", None)
    new = browser.ExportLink(old.href, "Your export from new", datetime.now(UTC))

    async def export_link(_: object) -> browser.ExportLink:
        if button.click.await_count:
            return new
        return old

    monkeypatch.setattr(browser, "POLL_SECONDS", 0)
    monkeypatch.setattr(browser, "FILE_POLL_SECONDS", 0)
    monkeypatch.setattr(browser, "_export_button", lambda _: button)
    monkeypatch.setattr(browser, "_export_link", export_link)
    attachment_ready = AsyncMock(side_effect=[False, True])
    monkeypatch.setattr(browser, "_export_attachment_ready", attachment_ready)
    ready = AsyncMock(side_effect=[False, True, False, True, True])
    monkeypatch.setattr(browser, "_export_ready", ready)
    destination = tmp_path / "new.csv"
    asyncio.run(browser._request_export(page, destination))

    assert ready.await_count == 5
    assert attachment_ready.await_count == 2
    button.click.assert_awaited_once()
    link.click.assert_awaited_once()
    download.save_as.assert_awaited_once_with(destination)


@pytest.mark.parametrize("link_changed", [False, True])
def test_download_retries_only_the_same_fresh_link(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, link_changed: bool
) -> None:
    download = SimpleNamespace(save_as=AsyncMock())
    link = SimpleNamespace(click=AsyncMock(side_effect=[TimeoutError, None]))

    @asynccontextmanager
    async def expect_download(*, timeout: int):
        assert timeout == 0
        future = asyncio.get_running_loop().create_future()
        future.set_result(download)
        yield SimpleNamespace(value=future)

    page = SimpleNamespace(url=browser.EXPORT_URL, expect_download=expect_download)
    export = browser.ExportLink("/fresh.csv", "Your export from today", None)
    latest = browser.ExportLink("/different.csv", export.label, None) if link_changed else export
    monkeypatch.setattr(browser, "_export_link", AsyncMock(return_value=latest))
    destination = tmp_path / "export.csv"

    if link_changed:
        with pytest.raises(browser.BrowserError, match="did not finish sending"):
            asyncio.run(browser._save_export(page, link, export, destination))
        link.click.assert_awaited_once()
        download.save_as.assert_not_awaited()
    else:
        asyncio.run(browser._save_export(page, link, export, destination))
        assert link.click.await_count == 2
        download.save_as.assert_awaited_once_with(destination)


def test_generation_timeout_leaves_existing_file_untouched(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    destination = tmp_path / "existing.csv"
    destination.write_text("Book Id,Title\n100,Previous Export\n")
    button = SimpleNamespace(click=AsyncMock())
    link = SimpleNamespace(click=AsyncMock())
    page = SimpleNamespace(get_by_role=Mock(return_value=SimpleNamespace(first=link)))

    @asynccontextmanager
    async def browser_context(*_: object, **__: object):
        yield SimpleNamespace(pages=[page])

    monkeypatch.setattr(browser, "SYNC_BROWSER_TIMEOUT_SECONDS", 0.03)
    monkeypatch.setattr(browser, "POLL_SECONDS", 0.002)
    monkeypatch.setattr(browser, "_browser", browser_context)
    monkeypatch.setattr(browser, "_open_export_page", AsyncMock())
    monkeypatch.setattr(browser, "_verify_export_page", AsyncMock())
    monkeypatch.setattr(browser, "_export_button", lambda _: button)
    monkeypatch.setattr(browser, "_export_ready", AsyncMock(return_value=True))
    monkeypatch.setattr(
        browser,
        "_export_link",
        AsyncMock(return_value=browser.ExportLink("/old.csv", "Your export from old", None)),
    )

    with pytest.raises(browser.BrowserError, match="Timed out waiting for a fresh"):
        browser.download_export(tmp_path / "profile", destination)

    button.click.assert_awaited_once()
    link.click.assert_not_awaited()
    assert destination.read_text() == "Book Id,Title\n100,Previous Export\n"


@pytest.mark.parametrize("system", ["Darwin", "Linux", "Windows"])
def test_unavailable_notification_service_can_be_retried(
    monkeypatch: pytest.MonkeyPatch, system: str
) -> None:
    monkeypatch.setattr(browser.platform, "system", lambda: system)
    if system == "Darwin":
        monkeypatch.setattr(browser.os, "getuid", lambda: 5, raising=False)
        monkeypatch.setattr(browser.Path, "stat", lambda _: SimpleNamespace(st_uid=5))
    run = Mock(side_effect=[FileNotFoundError(), None])
    monkeypatch.setattr(browser.subprocess, "run", run)

    assert not browser.notify_login_required()
    assert browser.notify_login_required()
    command = run.call_args.args[0]
    assert "goodreads-export login" in " ".join(command)
