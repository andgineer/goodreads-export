"""Test that `--prune` deletes only unread books and duplicated editions."""

import csv
from time import time

import pytest
from click.testing import CliRunner

from goodreads_export import scheduled_import as scheduled
from goodreads_export.main import main

COLUMNS = ["Title", "Author", "Book Id", "My Rating", "My Review", "Bookshelves", "ISBN", "ISBN13"]
LONG_REVIEW = "A long enough review to be sure that it was written for this very book. " * 2


def row(book_id, title, *, rating=0, review="", shelf="", author="Some Author"):
    return [title, author, book_id, rating, review, shelf, "", ""]


KEPT = row(1, "Kept Book", rating=5, review="Fine", shelf="read")


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        csv.writer(file).writerows([COLUMNS, *rows])


@pytest.fixture
def run_import(tmp_path):
    folder = tmp_path / "books"
    folder.mkdir()
    export = tmp_path / "export.csv"

    def run(rows, *args):
        write_csv(export, rows)
        result = CliRunner().invoke(main, ["import", str(folder), "-i", str(export), *args])
        names = {
            path.stem.removeprefix("Some Author - ")
            for subfolder in ("reviews", "toread")
            for path in (folder / subfolder).glob("*.md")
            if not path.stem.endswith(" - series")
        }
        return result, names

    return run


@pytest.mark.parametrize(
    "removed",
    [
        row(2, "Other", rating=4, review=LONG_REVIEW, shelf="read"),
        row(2, "Other", rating=4, shelf="read"),
        row(2, "Other", review="Dropped it", shelf="to-read"),
        row(2, "Other", rating=3, shelf="to-read"),
        row(2, "Other", shelf="read"),
        row(2, "Other", shelf="currently-reading"),
        row(2, "Other", shelf="to-read-again"),
        row(2, "Other"),
    ],
    ids=[
        "review",
        "rating",
        "to-read with review",
        "to-read with rating",
        "read without rating",
        "currently reading",
        "similar shelf",
        "no shelf",
    ],
)
def test_prune_keeps_books_that_could_be_read(run_import, removed):
    run_import([KEPT, removed])
    result, names = run_import([KEPT], "--prune")
    assert result.exit_code == 0, result.output
    assert names == {"Kept Book", "Other"}
    assert "Deleted 0 book files." in result.output


def test_prune_deletes_removed_to_read_only_on_request(run_import):
    still_listed = row(3, "Still Listed", shelf="to-read")
    run_import([KEPT, still_listed, row(2, "Removed", shelf="to-read")])
    result, names = run_import([KEPT, still_listed])
    assert names == {"Kept Book", "Still Listed", "Removed"}
    assert "Deleted" not in result.output
    result, names = run_import([KEPT, still_listed], "--prune")
    assert result.exit_code == 0, result.output
    assert names == {"Kept Book", "Still Listed"}
    assert "Deleted 1 book files." in result.output
    assert "Removed.md" in result.output


@pytest.mark.parametrize(
    ("removed_title", "exported_title", "review", "deleted"),
    [
        ("Пелагия и красный петух", "Pelagia (Sister Pelagia, #3)", LONG_REVIEW, True),
        ("Book", "Book (Cycle, #1)", "Great!", True),
        ("First", "Second", "Great!", False),
        ("First (Cycle, #1)", "Second (Cycle, #2)", LONG_REVIEW, False),
    ],
)
def test_prune_duplicates(run_import, removed_title, exported_title, review, deleted):
    removed = row(2, removed_title, rating=5, review=review, shelf="read")
    exported = row(3, exported_title, rating=5, review=review, shelf="read")
    run_import([removed, exported])
    result, names = run_import([exported], "--prune")
    assert result.exit_code == 0, result.output
    assert len(names) == (1 if deleted else 2)


def test_prune_keeps_same_review_of_another_author_or_not_exported(run_import):
    editions = [row(i, "Book", rating=5, review=LONG_REVIEW, shelf="read") for i in (2, 3)]
    other = row(4, "Book", rating=5, review=LONG_REVIEW, shelf="read", author="Other Author")
    _, before = run_import([*editions, other])
    assert len(before) == 3
    result, names = run_import([other], "--prune")
    assert result.exit_code == 0, result.output
    assert names == before


def test_prune_refuses_unrelated_export(run_import):
    run_import([row(2, "Mine", shelf="to-read")])
    result, names = run_import([], "--prune")
    assert result.exit_code == 1
    assert "Nothing deleted" in result.output
    assert names == {"Mine"}


def test_sync_prunes_only_on_request(tmp_path, monkeypatch):
    folder = tmp_path / "books"
    folder.mkdir()
    directory = tmp_path / "data"
    monkeypatch.setenv("GOODREADS_EXPORT_DATA_DIR", str(directory))
    directory.mkdir()
    settings = scheduled.Schedule(str(folder), "Fri", "03:00", time())
    scheduled._save_state(directory, scheduled.State(settings))
    rows = [KEPT, row(2, "Removed", shelf="to-read")]
    monkeypatch.setattr(
        scheduled.browser, "download_export", lambda _, dest, **__: write_csv(dest, rows)
    )
    runner = CliRunner()
    assert runner.invoke(main, ["sync"]).exit_code == 0
    rows.pop()
    removed = folder / "toread" / "Some Author - Removed.md"
    assert runner.invoke(main, ["sync"]).exit_code == 0
    assert removed.exists()
    result = runner.invoke(main, ["sync", "--prune"])
    assert result.exit_code == 0, result.output
    assert not removed.exists()
