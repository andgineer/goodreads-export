"""Use a dedicated Chromium profile to request a fresh Goodreads library export."""

from __future__ import annotations

import asyncio
import os
import platform
import re
import subprocess
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from pathlib import Path
from time import sleep
from urllib.parse import urlsplit

from playwright.async_api import BrowserContext, Error, Locator, Page, async_playwright
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

EXPORT_URL = "https://www.goodreads.com/review/import"
REQUEST_TIMEOUT_MS = 30_000
INSTALL_TIMEOUT_SECONDS = 300
SYNC_BROWSER_TIMEOUT_SECONDS = 300
LOGIN_TIMEOUT_SECONDS = 600
OPEN_RETRY_DELAYS_SECONDS = (60, 300)
POLL_SECONDS = 1
FILE_POLL_SECONDS = 3
LOGIN_COMMAND = "goodreads-export login"
LOGIN_MESSAGE = "Goodreads sign-in is required."

_EXPORT_LABEL = re.compile(r"^Your export from\b", re.IGNORECASE)
_EXPORT_TIME = re.compile(
    r"^Your export from\s+(\d{1,2}/\d{1,2}/\d{2,4})\s*[-–]\s*(\d{1,2}:\d{2})$",
    re.IGNORECASE,
)
_GENERATING = re.compile(
    r"generating (?:your|the) export|export (?:is )?in progress",
    re.IGNORECASE,
)
_NO_BOOKS = re.compile(r"once you.ve added some books", re.IGNORECASE)
_AUTH_PATHS = frozenset({"/user/new", "/user/sign_in", "/user/sign_up"})


class BrowserError(RuntimeError):
    """The browser or Goodreads export page could not complete the operation."""


class LoginRequired(BrowserError):  # noqa: N818
    """Goodreads explicitly requires authentication."""


class ExportForbiddenError(BrowserError):
    """Goodreads refused access to the export page."""


class ExportPageUnavailableError(BrowserError):
    """The export page did not open, so no export was requested."""


def _goodreads_path(url: str) -> str | None:
    parts = urlsplit(url)
    if parts.hostname in {"goodreads.com", "www.goodreads.com"}:
        return parts.path.rstrip("/") or "/"
    return None


def _auth_page(url: str) -> bool:
    path = _goodreads_path(url)
    return path in _AUTH_PATHS or bool(path and path.startswith("/ap/"))


async def _chromium_path() -> Path:
    async with async_playwright() as playwright:
        return Path(playwright.chromium.executable_path)


def chromium_ready() -> bool:
    """Check this Playwright version's local browser without launching or downloading it."""
    try:
        return asyncio.run(_chromium_path()).is_file()
    except (Error, OSError, RuntimeError):
        return False


def prepare() -> None:
    """Install Chromium once, without opening a profile or contacting Goodreads."""
    if not chromium_ready():
        _install_chromium()
        if not chromium_ready():
            raise BrowserError("Chromium is still missing. Check your Playwright installation.")


def _install_chromium() -> None:
    """Use the CLI's Playwright version and install only the full Chromium browser."""
    if os.environ.get("GOODREADS_EXPORT_NO_DOWNLOAD") == "1":
        raise BrowserError("Chromium is missing. Run goodreads-export prepare in a terminal.")
    print("Downloading Chromium for Goodreads imports...", file=sys.stderr, flush=True)
    try:
        subprocess.run(
            [sys.executable, "-m", "playwright", "install", "--no-shell", "chromium"],
            check=True,
            timeout=INSTALL_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise BrowserError(
            "Could not install Chromium. Check your connection and disk space, then retry.",
        ) from exc


@asynccontextmanager
async def _browser(profile: Path, *, headless: bool) -> AsyncIterator[BrowserContext]:
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        async with async_playwright() as playwright:
            if not Path(playwright.chromium.executable_path).is_file():
                await asyncio.to_thread(_install_chromium)
            context = await playwright.chromium.launch_persistent_context(
                profile,
                channel="chromium",
                headless=headless,
                accept_downloads=True,
                timeout=REQUEST_TIMEOUT_MS,
            )
            try:
                context.set_default_timeout(REQUEST_TIMEOUT_MS)
                if headless:
                    page = context.pages[0] if context.pages else await context.new_page()
                    await _use_chrome_user_agent(context, page)
                yield context
            finally:
                await context.close()
    except PlaywrightTimeoutError as exc:
        raise TimeoutError from exc
    except Error as exc:
        action = "complete the Goodreads export" if headless else "open Chromium for sign-in"
        raise BrowserError(
            f"Chromium could not {action}. Check browser setup and connectivity.",
        ) from exc


async def _use_chrome_user_agent(context: BrowserContext, page: Page) -> None:
    """Use the same Chrome user agent in both browser modes."""
    user_agent = await page.evaluate("navigator.userAgent")
    if "HeadlessChrome/" in user_agent:
        session = await context.new_cdp_session(page)
        await session.send(
            "Network.setUserAgentOverride",
            {"userAgent": user_agent.replace("HeadlessChrome/", "Chrome/")},
        )


def _export_button(page: Page) -> Locator:
    return (
        page.get_by_role("button", name="Export Library", exact=True)
        .or_(page.get_by_role("link", name="Export Library", exact=True))
        .first
    )


async def _open_export_page(page: Page) -> None:
    response = await page.goto(EXPORT_URL, wait_until="domcontentloaded")
    if _auth_page(page.url) or (response and response.status == HTTPStatus.UNAUTHORIZED):
        raise LoginRequired(LOGIN_MESSAGE)
    if response and response.status == HTTPStatus.FORBIDDEN:
        raise ExportForbiddenError("Goodreads refused access to the export page (HTTP 403).")
    if response and not response.ok:
        message = f"Goodreads export page returned HTTP {response.status}."
        if response.status >= HTTPStatus.INTERNAL_SERVER_ERROR:
            raise ExportPageUnavailableError(message)
        raise BrowserError(message)


async def _verify_export_page(page: Page) -> None:
    while _goodreads_path(page.url) == "/review/import":
        if (
            await _export_button(page).is_visible()
            or await page.get_by_text(_GENERATING).first.is_visible()
        ):
            return
        if await page.get_by_text(_NO_BOOKS).first.is_visible():
            raise BrowserError(
                "Goodreads requires at least one book in your library before export.",
            )
        await asyncio.sleep(POLL_SECONDS)
    if _auth_page(page.url):
        raise LoginRequired(LOGIN_MESSAGE)
    raise BrowserError("Goodreads did not open the export page.")


async def _login_visible(profile: Path) -> None:
    async with _browser(profile, headless=False) as context:
        page = context.pages[0] if context.pages else await context.new_page()
        try:
            await _open_export_page(page)
        except LoginRequired:
            print(
                "Sign in to Goodreads in the Chromium window to continue.",
                file=sys.stderr,
                flush=True,
            )

        # The provider can return to the Goodreads home page instead of the export page.
        # External provider pages and Goodreads authentication paths need to stay untouched.
        while context.pages:
            for current in context.pages:
                path = _goodreads_path(current.url)
                if path and not _auth_page(current.url):
                    if path != "/review/import":
                        try:
                            await _open_export_page(current)
                        except LoginRequired:
                            continue
                    await _verify_export_page(current)
                    return
            await asyncio.sleep(POLL_SECONDS)
    raise LoginRequired(LOGIN_MESSAGE)


async def _ensure_authenticated(profile: Path, *, interactive: bool) -> None:
    try:
        async with (
            _browser(profile, headless=True) as context,
            asyncio.timeout(REQUEST_TIMEOUT_MS / 1000),
        ):
            page = context.pages[0] if context.pages else await context.new_page()
            await _open_export_page(page)
            await _verify_export_page(page)
    except (LoginRequired, ExportForbiddenError):
        if not interactive:
            raise
    except TimeoutError as exc:
        raise BrowserError("Timed out verifying access to the Goodreads export page.") from exc
    else:
        return

    try:
        async with asyncio.timeout(LOGIN_TIMEOUT_SECONDS):
            await _login_visible(profile)
    except TimeoutError as exc:
        raise LoginRequired("Goodreads sign-in did not finish in time.") from exc


def ensure_authenticated(profile: Path, *, interactive: bool) -> None:
    """Verify the export page is accessible, prompting for sign-in when requested."""
    asyncio.run(_ensure_authenticated(profile, interactive=interactive))


@dataclass(frozen=True)
class ExportLink:
    """The link and timestamp Goodreads presents for an export."""

    href: str
    label: str
    created: datetime | None


def _created_at(label: str, timestamp: str | None) -> datetime | None:
    if timestamp:
        with suppress(ValueError):
            return datetime.fromisoformat(timestamp)
    match = _EXPORT_TIME.fullmatch(label)
    if match:
        date, time = match.groups()
        for year_format in ("%Y", "%y"):
            with suppress(ValueError):
                return datetime.strptime(f"{date} {time}", f"%m/%d/{year_format} %H:%M")
    return None


def _fresh_export(
    previous: ExportLink | None,
    current: ExportLink,
    *,
    generated: bool,
    requested_at: datetime,
) -> bool:
    if not generated:
        return False
    created = current.created
    if created is not None:
        earliest = requested_at.replace(second=0, microsecond=0)
        if created.tzinfo is None:
            # Visible labels omit the timezone. Reject dates that could not
            # be from this request in any timezone.
            earliest = earliest.replace(tzinfo=None) - timedelta(hours=12)
        if created < earliest:
            return False
    if previous is None:
        return True
    if previous.created is None:
        return created is not None or (current.href, current.label) != (
            previous.href,
            previous.label,
        )
    # A reused URL and unchanged minute label cannot distinguish an old file
    # resurfacing from a new export made in the same minute.
    if created is None or (previous.created.tzinfo is None) != (created.tzinfo is None):
        return False
    return created > previous.created or (
        created == previous.created and current.href != previous.href
    )


async def _export_link(link: Locator) -> ExportLink | None:
    if not await link.is_visible():
        return None
    href = await link.get_attribute("href")
    if not href:
        return None
    label = " ".join((await link.inner_text()).split())
    time = link.locator("time[datetime]").first
    timestamp = await time.get_attribute("datetime") if await time.count() else None
    return ExportLink(href, label, _created_at(label, timestamp))


async def _export_ready(page: Page, button: Locator) -> bool:
    if _auth_page(page.url):
        raise LoginRequired(LOGIN_MESSAGE)
    if _goodreads_path(page.url) != "/review/import":
        raise BrowserError("Goodreads left the export page while generating the file.")
    generating = await page.get_by_text(_GENERATING).first.is_visible()
    return not generating and await button.is_visible() and await button.is_enabled()


async def _request_export(page: Page, destination: Path) -> None:
    button = _export_button(page)
    while not await _export_ready(page, button):
        # Let a prior request finish before taking a baseline or clicking.
        await asyncio.sleep(POLL_SECONDS)

    link = page.get_by_role("link", name=_EXPORT_LABEL).first
    previous = await _export_link(link)
    requested_at = datetime.now(UTC)
    try:
        await button.click()
    except PlaywrightTimeoutError as exc:
        raise BrowserError("Timed out clicking Export Library on the Goodreads page.") from exc
    print("Requested Goodreads export. Waiting for the new download link.", flush=True)
    generated = False
    while True:
        if await _export_ready(page, button):
            current = await _export_link(link)
            if current and _fresh_export(
                previous,
                current,
                generated=generated,
                requested_at=requested_at,
            ):
                if not await _export_attachment_ready(page, current.href):
                    await asyncio.sleep(FILE_POLL_SECONDS)
                    continue
                await _save_export(page, link, current, destination)
                return
        else:
            generated = True
        await asyncio.sleep(POLL_SECONDS)


async def _export_attachment_ready(page: Page, href: str) -> bool:
    """Wait for the file itself because Goodreads can publish its link before serving it."""
    ready: bool = await page.evaluate(
        """async href => {
            const url = new URL(href, location.href);
            if (url.origin !== location.origin) return false;
            const response = await fetch(url, {method: 'HEAD', cache: 'no-store'});
            const disposition = response.headers.get('content-disposition') || '';
            return response.ok && /^attachment\\b/i.test(disposition);
        }""",
        href,
    )
    return ready


async def _save_export(page: Page, link: Locator, export: ExportLink, destination: Path) -> None:
    for retry in (False, True):
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT_MS / 1000):
                async with page.expect_download(timeout=0) as pending:
                    await link.click()
                download = await pending.value
                await download.save_as(destination)
            return
        except TimeoutError as exc:
            if _auth_page(page.url):
                raise LoginRequired(LOGIN_MESSAGE) from exc
            if retry or await _export_link(link) != export:
                raise BrowserError("Goodreads did not finish sending the fresh CSV file.") from exc
            print("Goodreads did not send the CSV. Retrying the same export link.", flush=True)


async def _download_export(profile: Path, destination: Path, *, headless: bool = True) -> None:
    step = "starting Chromium"
    try:
        async with (
            _browser(profile, headless=headless) as context,
            asyncio.timeout(SYNC_BROWSER_TIMEOUT_SECONDS),
        ):
            page = context.pages[0] if context.pages else await context.new_page()
            try:
                await _open_export_page(page)
            except PlaywrightTimeoutError as exc:
                raise ExportPageUnavailableError(
                    "Timed out opening the Goodreads export page.",
                ) from exc
            except Error as exc:
                raise ExportPageUnavailableError(
                    "Could not connect to the Goodreads export page.",
                ) from exc
            step = "waiting for the Export Library button"
            await _verify_export_page(page)
            step = "waiting for a fresh Goodreads export to download"
            await _request_export(page, destination)
    except TimeoutError as exc:
        raise BrowserError(f"Timed out {step}.") from exc


def _download_headless(profile: Path, destination: Path, retry_delays: tuple[int, ...]) -> None:
    for delay in retry_delays:
        try:
            asyncio.run(_download_export(profile, destination))
        except ExportPageUnavailableError as exc:
            print(f"{exc} Retrying in {delay} seconds.", flush=True)
            sleep(delay)
        else:
            return
    asyncio.run(_download_export(profile, destination))


def download_export(
    profile: Path,
    destination: Path,
    *,
    visible_fallback: bool = False,
    retry_opening: bool = False,
) -> None:
    """Generate a new CSV, optionally retrying visibly or when the export page does not open."""
    try:
        _download_headless(
            profile,
            destination,
            OPEN_RETRY_DELAYS_SECONDS if retry_opening else (),
        )
    except ExportForbiddenError as exc:
        if not visible_fallback:
            raise ExportForbiddenError(
                f"{exc} Try a visible import with {LOGIN_COMMAND}.",
            ) from exc
        asyncio.run(_download_export(profile, destination, headless=False))


_WINDOWS_NOTIFICATION = """
$ErrorActionPreference = 'Stop'
if (-not [Environment]::UserInteractive) { exit 1 }
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$icon = New-Object System.Windows.Forms.NotifyIcon
try {
    $script:shown = $false
    $icon.add_BalloonTipShown({ $script:shown = $true })
    $icon.Icon = [System.Drawing.SystemIcons]::Warning
    $icon.Visible = $true
    $icon.ShowBalloonTip(
        4000,
        'Goodreads sign-in required',
        'Sign in from the Obsidian plugin, or run goodreads-export login.',
        'Warning'
    )
    $deadline = [DateTime]::UtcNow.AddSeconds(8)
    while (-not $script:shown -and [DateTime]::UtcNow -lt $deadline) {
        [System.Windows.Forms.Application]::DoEvents()
        Start-Sleep -Milliseconds 100
    }
    if (-not $script:shown) { exit 1 }
    Start-Sleep -Seconds 4
} finally {
    $icon.Dispose()
}
"""


def notify_login_required() -> bool:
    """Submit a native notification, returning false when delivery is unavailable."""
    title = "Goodreads sign-in required"
    message = f"Sign in from the Obsidian plugin, or run {LOGIN_COMMAND}."
    system = platform.system()
    if system == "Darwin":
        command = [
            "/usr/bin/osascript",
            "-e",
            f'display notification "{message}" with title "{title}"',
        ]
    elif system == "Linux":
        command = ["notify-send", "--app-name=Goodreads Export", title, message]
    elif system == "Windows":
        command = [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-WindowStyle",
            "Hidden",
            "-Command",
            _WINDOWS_NOTIFICATION,
        ]
    else:
        return False
    try:
        if system == "Darwin" and Path("/dev/console").stat().st_uid != os.getuid():
            return False
        subprocess.run(command, check=True, timeout=20, capture_output=True)  # noqa: S603
    except (OSError, subprocess.SubprocessError):
        return False
    return True
