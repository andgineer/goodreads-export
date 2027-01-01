import json
import subprocess
import sys
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest

from goodreads_export import version


class Distribution:
    def __init__(self, direct_url: dict | None):
        self.direct_url = direct_url

    def read_text(self, name: str) -> str | None:
        assert name == "direct_url.json"
        return None if self.direct_url is None else json.dumps(self.direct_url)


def _git(folder: Path, *args: str) -> str:
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false")
    return subprocess.run(
        ["git", *identity, *args], cwd=folder, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    """A released checkout whose path needs URL quoting, installed as editable."""
    folder = tmp_path / "source checkout"
    folder.mkdir()
    _git(folder, "init", "-q")
    (folder / "code.py").write_text("", encoding="utf-8")
    _git(folder, "add", ".")
    _git(folder, "commit", "-qm", "work")
    _git(folder, "-c", "tag.gpgsign=false", "tag", "v1.2.3")
    _git(folder, "-c", "tag.gpgsign=false", "tag", "9.9.9")
    installed = Distribution({"url": folder.as_uri(), "dir_info": {"editable": True}})
    monkeypatch.setattr(version, "distribution", lambda _: installed)
    monkeypatch.setattr(version, "version", lambda _: "0.0.1")
    return folder


def test_an_editable_install_follows_its_checkout(checkout):
    assert version.source_checkout() == checkout
    assert version.current_version() == "1.2.3"

    (checkout / "code.py").write_text("changed = True\n", encoding="utf-8")
    released = _git(checkout, "rev-parse", "--short=7", "HEAD")
    assert version.current_version() == f"1.2.3+g{released}.dirty"

    _git(checkout, "commit", "-qam", "next")
    following = _git(checkout, "rev-parse", "--short=7", "HEAD")
    assert version.current_version() == f"1.2.3+g{following}"


def test_a_checkout_without_release_tags_reports_the_installed_version(checkout):
    _git(checkout, "tag", "-d", "v1.2.3")
    assert version.current_version() == "0.0.1"


def test_an_absent_checkout_reports_the_installed_version(checkout, monkeypatch):
    monkeypatch.setattr(version, "source_checkout", lambda: checkout / "gone")
    assert version.current_version() == "0.0.1"


@pytest.mark.parametrize(
    "direct_url",
    [
        {"url": "file:///src/goodreads-export", "dir_info": {}},
        {"url": "file:///w/goodreads_export-1.0.0-py3-none-any.whl", "archive_info": {}},
        None,
    ],
)
def test_an_ordinary_install_never_asks_git(monkeypatch, direct_url):
    monkeypatch.setattr(version, "distribution", lambda _: Distribution(direct_url))
    monkeypatch.setattr(version, "version", lambda _: "1.0.0")
    monkeypatch.setattr(version, "checkout_version", lambda _: pytest.fail("asked Git"))
    assert version.current_version() == "1.0.0"


def test_a_missing_distribution_is_not_a_source_checkout(monkeypatch):
    def missing(name):
        raise PackageNotFoundError(name)

    monkeypatch.setattr(version, "distribution", missing)
    assert version.source_checkout() is None


def test_importing_the_package_does_not_resolve_its_version():
    code = "import sys, goodreads_export; sys.exit('goodreads_export.version' in sys.modules)"
    subprocess.run([sys.executable, "-c", code], check=True)
