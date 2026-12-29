"""Test that two notes with the same Goodreads ID are rejected across book folders."""

import csv
from pathlib import Path

import pytest
from click.testing import CliRunner

from goodreads_export.main import main

NOTE = "[[Jane Doe]]: [Book](https://www.goodreads.com/book/show/42)\n"


@pytest.fixture
def duplicates(tmp_path: Path) -> list[Path]:
    (tmp_path / "authors").mkdir()
    paths = [tmp_path / subfolder / "Book.md" for subfolder in ("reviews", "toread")]
    for path in paths:
        path.parent.mkdir()
        path.write_text(NOTE, encoding="utf-8")
    return paths


def assert_rejected(args: list[str], duplicates: list[Path]) -> None:
    result = CliRunner().invoke(main, args)
    assert result.exit_code == 1, result.output
    assert "Duplicate book ID 42" in result.output
    for path in duplicates:
        assert str(path) in result.output


def test_check_rejects_duplicates_across_folders(tmp_path: Path, duplicates: list[Path]) -> None:
    assert_rejected(["check", str(tmp_path)], duplicates)


def test_import_keeps_duplicates_across_folders_untouched(
    tmp_path: Path, duplicates: list[Path]
) -> None:
    export = tmp_path / "export.csv"
    with export.open("w", encoding="utf-8", newline="") as file:
        csv.writer(file).writerows(
            [
                [
                    "Title",
                    "Author",
                    "Book Id",
                    "My Rating",
                    "My Review",
                    "Bookshelves",
                    "ISBN",
                    "ISBN13",
                ],
                ["Book", "Jane Doe", 42, 5, "Goodreads review", "read", "", ""],
            ]
        )

    assert_rejected(["import", str(tmp_path), "-i", str(export)], duplicates)

    notes = [path for folder in ("reviews", "toread") for path in (tmp_path / folder).iterdir()]
    assert sorted(notes) == sorted(duplicates)
    assert all(path.read_text(encoding="utf-8") == NOTE for path in duplicates)
