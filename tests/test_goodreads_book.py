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


@pytest.fixture(params=[True, False], ids=["preferred-first", "old-first"])
def ordered_authors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> Path:
    authors = tmp_path / "authors"
    glob = Path.glob

    def ordered_glob(folder: Path, pattern: str, **kwargs):
        paths = glob(folder, pattern, **kwargs)
        if folder == authors:
            return iter(sorted(paths, reverse=request.param))
        return paths

    monkeypatch.setattr(Path, "glob", ordered_glob)
    return authors


def test_merge_an_author_with_existing_aliases(tmp_path: Path, ordered_authors: Path) -> None:
    rows = "First,Old,1,5,Good,read,,\nSecond,Preferred,2,4,Great,read,,\n"
    import_books(tmp_path, rows)
    authors = ordered_authors
    old = authors / "Old.md"
    preferred = authors / "Preferred.md"
    alias = Library().author_factory("Alias").content
    old.write_text(old.read_text(encoding="utf-8") + alias, encoding="utf-8")
    preferred.write_text(
        preferred.read_text(encoding="utf-8") + old.read_text(encoding="utf-8") + "My notes\n",
        encoding="utf-8",
    )
    before = preferred.read_bytes()
    import_books(tmp_path, rows + "Third,Alias,3,5,Great,read,,\n")
    assert list(authors.glob("*.md")) == [preferred]
    assert preferred.read_bytes() == before
    loaded = Library(tmp_path)
    assert {book.author.name for book in loaded.books.values()} == {"Preferred"}


def test_merge_three_pages_only_once(tmp_path: Path, ordered_authors: Path) -> None:
    rows = "First,Old,1,5,Good,read,,\nSecond,Preferred,2,4,Great,read,,\nThird,Alias,3,4,,read,,\n"
    import_books(tmp_path, rows)
    old = ordered_authors / "Old.md"
    preferred = ordered_authors / "Preferred.md"
    old.write_bytes(old.read_bytes() + (ordered_authors / "Alias.md").read_bytes())
    kept = preferred.read_bytes() + old.read_bytes()
    preferred.write_bytes(kept)

    library = Library(tmp_path)
    library.merge_author_names()
    assert library.stat.authors_renamed == 2
    assert list(ordered_authors.glob("*.md")) == [preferred]
    assert preferred.read_bytes() == kept
    assert {library.authors[name].path for name in ("Old", "Preferred", "Alias")} == {preferred}
    library.merge_author_names()
    assert library.stat.authors_renamed == 2
    assert {book.author.path for book in Library(tmp_path).books.values()} == {preferred}


@pytest.mark.parametrize("command", ["merge", "import"])
def test_keep_old_note_with_preferred_name_first(
    tmp_path: Path, ordered_authors: Path, command: str
) -> None:
    rows = '"First (Cycle, #1)",Old,1,5,Old review,read,,\nSecond,Preferred,2,0,,to-read,,\n'
    import_books(tmp_path, rows)
    old = ordered_authors / "Old.md"
    preferred = ordered_authors / "Preferred.md"
    kept = preferred.read_bytes() + old.read_bytes() + b"Personal notes\n"
    old.write_bytes(kept)
    reviews = tmp_path / "reviews"
    second = tmp_path / "toread" / "Preferred - Second.md"
    second.write_bytes(second.read_bytes() + b"Preferred is mentioned here\n")

    args = [command, str(tmp_path)]
    if command == "import":
        args.extend(["-i", str(tmp_path / "export.csv")])
    result = CliRunner().invoke(main, args)
    assert result.exit_code == 0, result.output
    assert "Renamed 1 authors." in result.output
    assert list(ordered_authors.glob("*.md")) == [old]
    assert old.read_bytes() == kept
    first = reviews / "Preferred - First (Cycle @1).md"
    series = reviews / "Preferred - Cycle - series.md"
    assert set(reviews.glob("*.md")) == {first, series}
    for path in (first, second, series):
        assert "[[Old]]" in path.read_text(encoding="utf-8")
    assert "[[Preferred - Cycle - series]]" in first.read_text(encoding="utf-8")
    assert "Old review" in first.read_text(encoding="utf-8")
    assert "Preferred is mentioned here" in second.read_text(encoding="utf-8")

    rows += "Third,Old,3,5,New,read,,\nFourth,Preferred,4,5,New,read,,\n"
    import_books(tmp_path, rows)
    loaded = Library(tmp_path)
    assert len(loaded.books) == 4
    assert all(
        book.author.path == old and book.author.name == "Preferred"
        for book in loaded.books.values()
    )
    assert list(ordered_authors.glob("*.md")) == [old]
    before = {path: path.read_bytes() for path in tmp_path.rglob("*.md")}
    import_books(tmp_path, rows)
    assert {path: path.read_bytes() for path in tmp_path.rglob("*.md")} == before


def test_merge_preserves_author_name_in_free_text(tmp_path: Path) -> None:
    rows = (
        '"Old stories (Sci-Fi, #1)",Old,1,5,Old review,read,,\nSecond,Preferred,2,4,Great,read,,\n'
    )
    import_books(tmp_path, rows)
    old = tmp_path / "authors" / "Old.md"
    preferred = old.with_name("Preferred.md")
    preferred.write_bytes(preferred.read_bytes() + old.read_bytes())
    book = tmp_path / "reviews" / "Old - Old stories (Sci-Fi @1).md"
    before = (
        book.read_text(encoding="utf-8") + "Old personal text [[AnotherOld - Sci-Fi - series]]\n"
    )
    book.write_text(before, encoding="utf-8")
    result = CliRunner().invoke(main, ["merge", str(tmp_path)])
    assert result.exit_code == 0, result.output
    after = book.with_name("Preferred - Old stories (Sci-Fi @1).md").read_text(encoding="utf-8")
    assert after == before.replace("[[Old]]", "[[Preferred]]", 1).replace(
        "[[Old - Sci-Fi - series]]", "[[Preferred - Sci-Fi - series]]"
    )


def test_merge_resolves_the_sanitized_author_link(tmp_path: Path) -> None:
    rows = "First,Old: Jr,1,5,Good,read,,\nSecond,Preferred,2,4,Great,read,,\n"
    import_books(tmp_path, rows)
    old = tmp_path / "authors" / "Old Jr.md"
    preferred = old.with_name("Preferred.md")
    kept = preferred.read_bytes() + old.read_bytes() + b"Personal notes\n"
    old.write_bytes(kept)
    import_books(tmp_path, rows)
    assert old.read_bytes() == kept
    assert not preferred.exists()
    assert {book.author.name for book in Library(tmp_path).books.values()} == {"Preferred"}


def test_merge_preserves_both_books_with_the_same_title(tmp_path: Path) -> None:
    import_books(tmp_path, "Book 1984,Old,1,5,Good,read,,\nBook 1984,Preferred,2,4,Great,read,,\n")
    old = tmp_path / "authors" / "Old.md"
    preferred = old.with_name("Preferred.md")
    preferred.write_bytes(preferred.read_bytes() + old.read_bytes())
    result = CliRunner().invoke(main, ["merge", str(tmp_path)])
    assert result.exit_code == 0, result.output
    books = Library(tmp_path).books
    assert {key: book.review for key, book in books.items()} == {"1": "Good", "2": "Great"}

    # New books under the old spelling also use the preferred filename on later imports.
    import_books(tmp_path, "Book 1984,Old,9,5,Later,read,,\n")
    books = Library(tmp_path).books
    assert {key: book.review for key, book in books.items()} == {
        "1": "Good",
        "2": "Great",
        "9": "Later",
    }


def test_merge_does_not_overwrite_another_series_note(tmp_path: Path) -> None:
    rows = '"One (Cycle, #1)",Old,1,5,Good,read,,\n"Two (Cycle, #2)",Preferred,2,4,Great,read,,\n'
    import_books(tmp_path, rows)
    old = tmp_path / "authors" / "Old.md"
    preferred = old.with_name("Preferred.md")
    preferred.write_bytes(preferred.read_bytes() + old.read_bytes())
    series = tmp_path / "reviews" / "Preferred - Cycle - series.md"
    series.write_bytes(series.read_bytes() + b"Personal notes\n")
    before = {path: path.read_bytes() for path in tmp_path.rglob("*.md")}
    result = CliRunner().invoke(main, ["merge", str(tmp_path)])
    assert result.exit_code != 0
    assert series.name in result.output
    assert {path: path.read_bytes() for path in tmp_path.rglob("*.md")} == before


@pytest.mark.parametrize("extra", ["Old", "Another"])
def test_ambiguous_author_pages_are_left_alone(
    tmp_path: Path, ordered_authors: Path, extra: str
) -> None:
    import_books(tmp_path, "First,Old,1,5,Good,read,,\nSecond,Preferred,2,4,Great,read,,\n")
    old = ordered_authors / "Old.md"
    preferred = ordered_authors / "Preferred.md"
    original = preferred.read_bytes()
    old.write_bytes(original + old.read_bytes() + b"First note\n")
    other = Library().author_factory(extra).content.encode()
    preferred.write_bytes(original + other + b"Second note\n")
    before = {path: path.read_bytes() for path in tmp_path.rglob("*.md")}
    result = CliRunner().invoke(main, ["merge", str(tmp_path)])
    assert result.exit_code != 0
    assert "Preferred" in result.output
    assert {path: path.read_bytes() for path in tmp_path.rglob("*.md")} == before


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
