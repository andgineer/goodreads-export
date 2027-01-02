from os import mkdir
from pathlib import Path

from click.testing import CliRunner

from goodreads_export.goodreads_book import GoodreadsBooks
from goodreads_export.library import Library
from goodreads_export.log import Log


def test_libraries_track_authors_independently() -> None:
    first = Library()
    second = Library()
    assert first.stat.register_author("Terry Pratchett")
    assert second.stat.register_author("Terry Pratchett")
    assert not first.stat.register_author("Terry Pratchett")


def test_library_load(test_case):
    log = Log()
    runner = CliRunner()
    with runner.isolated_filesystem():
        mkdir("books")
        folder = Path("books")
        test_case.copy_existed(folder)
        books = Library(folder, log)
    assert len(books.books) == len(test_case.meta["existed"]["books"])
    assert sorted(book.title for book in books.books.values()) == sorted(
        [book["title"] for book in test_case.meta["existed"]["books"]]
    )
    assert sorted(book.author.name for book in books.books.values()) == sorted(
        [book["author"] for book in test_case.meta["existed"]["books"]]
    )
    assert sorted(author.name for author in books.authors.values()) == sorted(
        [author["name"] for author in test_case.meta["existed"]["authors"]]
    )


def test_library_merge(test_case):
    log = Log()
    runner = CliRunner()
    with runner.isolated_filesystem():
        mkdir("books")
        folder = Path("books")
        test_case.copy_existed(folder)
        library = Library(folder, log)
        library.merge_author_names()


def test_reimport_keeps_review_with_calibre_link(tmp_path: Path) -> None:
    export = tmp_path / "export.csv"
    export.write_text(
        "Title,Author,Book Id,My Rating,My Review,Bookshelves,ISBN,ISBN13\n"
        "Title,Some Author,1,5,"
        "<p>Before the link.</p>"
        "<p><a href='calibre://search/_?q=inside+review'>Search in Calibre</a></p>"
        "<p>After the link.</p>,read,,\n",
        encoding="utf-8",
    )
    stats = []
    for _ in range(3):
        library = Library(tmp_path / "books")
        library.dump(GoodreadsBooks(str(export)))
        stats.append((library.stat.books_added, library.stat.books_changed))

    assert stats == [(1, 0), (0, 0), (0, 0)]
    assert Library(tmp_path / "books").books["1"].review == (
        "Before the link.\n\n"
        "[Search in Calibre](calibre://search/_?q=inside+review)\n\n"
        "After the link."
    )


def test_reimport_keeps_title_with_bracket(tmp_path: Path) -> None:
    export = tmp_path / "export.csv"
    export.write_text(
        "Book Id,Title,Author,My Rating,My Review,Bookshelves,ISBN,ISBN13\n"
        "42,Unusual ] Title,Jane Doe,5,Plain review,read,,\n",
        encoding="utf-8",
    )
    Library(tmp_path / "books").dump(GoodreadsBooks(str(export)))
    library = Library(tmp_path / "books")
    library.dump(GoodreadsBooks(str(export)))

    assert (library.stat.books_added, library.stat.books_changed) == (0, 0)
    assert library.books["42"].title == "Unusual ] Title"
