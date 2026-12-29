from os import mkdir
from pathlib import Path

import pytest
from click.testing import CliRunner

from goodreads_export.clean_file_name import clean_file_name
from goodreads_export.library import Library
from goodreads_export.main import main


@pytest.mark.parametrize(
    "file_name, expected_result",
    [
        ("This is an * example|file_name?.pdf", "This is an x example_file_name.pdf"),
        ("This_is_a#file_,%[name]", "This_is_a@file_ percent(name)"),
        ("Invalid/file:\\name", "Invalid_file_name"),
    ],
)
def test_clean_filename(file_name, expected_result):
    """Test that the characters in not_allowed is replaced with spaces."""
    assert clean_file_name(file_name) == expected_result


def import_books(folder: Path, rows: str) -> None:
    export = folder / "export.csv"
    export.write_text(
        "Title,Author,Book Id,My Rating,My Review,Bookshelves,ISBN,ISBN13\n" + rows,
        encoding="utf-8",
    )
    result = CliRunner().invoke(main, ["import", str(folder), "-i", str(export)])
    assert result.exit_code == 0, result.output


def test_blank_author_does_not_interrupt_import(tmp_path: Path) -> None:
    rows = "Ok,Jane Doe,1,5,Good,read,,\nFirst,,2,5,Good,read,,\nLast,Ann Lee,3,5,Good,read,,\n"
    import_books(tmp_path, rows)
    loaded = Library(tmp_path)
    assert {book_id: book.author.name for book_id, book in loaded.books.items()} == {
        "1": "Jane Doe",
        "2": "nan",
        "3": "Ann Lee",
    }


def test_author_spacing_in_new_books_and_series(tmp_path: Path) -> None:
    rows = (
        '"First (Cycle, #1)",Some    Author,1,5,Good,read,,\nSecond,Some Author,2,4,Great,read,,\n'
    )
    import_books(tmp_path, rows)
    assert [path.stem for path in (tmp_path / "authors").glob("*.md")] == ["Some Author"]
    reviews = tmp_path / "reviews"
    series = reviews / "Some Author - Cycle - series.md"
    assert "[[Some Author]]" in series.read_text(encoding="utf-8")
    first = reviews / "Some Author - First (Cycle @1).md"
    assert "[[Some Author - Cycle - series]]" in first.read_text(encoding="utf-8")
    before = {path: path.read_bytes() for path in tmp_path.rglob("*.md")}
    import_books(tmp_path, rows)
    assert {path: path.read_bytes() for path in tmp_path.rglob("*.md")} == before


def test_author_spacing_reuses_an_old_page_without_rewriting_notes(tmp_path: Path) -> None:
    (tmp_path / "authors").mkdir()
    author = Library(tmp_path).author_factory("Some   Author")
    rows = "First,Some   Author,1,5,Good,read,,\n"
    import_books(tmp_path, rows)
    first = tmp_path / "reviews" / "Some   Author - First.md"
    first.write_text(first.read_text(encoding="utf-8") + "\nMy notes\n", encoding="utf-8")
    old = {path: path.read_bytes() for path in (author.path, first)}
    import_books(tmp_path, rows + "Second,Some Author,2,5,Great,read,,\n")
    assert list((tmp_path / "authors").glob("*.md")) == [author.path]
    assert {path: path.read_bytes() for path in old} == old
    second = tmp_path / "reviews" / "Some   Author - Second.md"
    assert "[[Some   Author]]" in second.read_text(encoding="utf-8")


def test_author_spacing_does_not_merge_distinct_existing_pages(tmp_path: Path) -> None:
    (tmp_path / "authors").mkdir()
    library = Library(tmp_path)
    for name in ("Some  Author", "Some   Author"):
        library.author_factory(name)
    import_books(tmp_path, "First,Some  Author,1,5,Good,read,,\nSecond,Some Author,2,5,Ok,read,,\n")
    loaded = Library(tmp_path)
    assert set(loaded.authors) == {"Some  Author", "Some   Author", "Some Author"}
    assert loaded.books["1"].author.name == "Some  Author"
    assert loaded.books["2"].author.name == "Some Author"


@pytest.mark.parametrize("preferred_first", [True, False])
def test_merge_an_author_with_existing_aliases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, preferred_first: bool
) -> None:
    rows = "First,Old,1,5,Good,read,,\nSecond,Preferred,2,4,Great,read,,\n"
    import_books(tmp_path, rows)
    authors = tmp_path / "authors"
    old = authors / "Old.md"
    preferred = authors / "Preferred.md"
    alias = Library().author_factory("Alias").content
    old.write_text(old.read_text(encoding="utf-8") + alias, encoding="utf-8")
    preferred.write_text(
        preferred.read_text(encoding="utf-8") + old.read_text(encoding="utf-8") + "My notes\n",
        encoding="utf-8",
    )
    before = preferred.read_bytes()
    glob = Path.glob

    def ordered_glob(folder: Path, pattern: str):
        paths = glob(folder, pattern)
        if folder == authors:
            return iter(sorted(paths, reverse=preferred_first))
        return paths

    monkeypatch.setattr(Path, "glob", ordered_glob)
    import_books(tmp_path, rows + "Third,Alias,3,5,Great,read,,\n")
    assert list(authors.glob("*.md")) == [preferred]
    assert preferred.read_bytes() == before
    loaded = Library(tmp_path)
    assert {book.author.name for book in loaded.books.values()} == {"Preferred"}


def test_success(test_case):
    runner = CliRunner()
    with runner.isolated_filesystem():
        with open("goodreads_library_export.csv", "w", encoding="utf8") as f:
            f.write(test_case.csv.open("r", encoding="utf8").read())
        mkdir("books")
        test_case.copy_existed(Path("books"))
        result = runner.invoke(
            main,
            [
                "import",
                "books",
            ],
        )
        print(result.output)
        assert result.exit_code == 0, f"stdout: {result.output}"
        assert test_case.check("./books"), test_case.diff
        assert "Saved book" not in result.output  # should be only with --verbose


def test_merge_only(test_case):
    runner = CliRunner()
    with runner.isolated_filesystem():
        mkdir("books")
        test_case.copy_existed(Path("books"))
        result = runner.invoke(
            main,
            [
                "merge",
                "books",
            ],
        )
        assert result.exit_code == 0, f"stdout: {result.output}"
        assert test_case.check("./books", test_case.merged_folder), test_case.diff
