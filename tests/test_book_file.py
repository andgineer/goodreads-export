from html import escape
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

import pytest
from markdown_it import MarkdownIt

import goodreads_export.book_file
from goodreads_export.book_file import BookFile, ParseError
from goodreads_export.library import Library


@pytest.mark.parametrize(
    ("title", "search_title"),
    [
        ("Mort (Discworld, #4; Death, #1)", "Mort"),
        ("L'été & moi (Part One) (Chronicles, #1.5)", "L'été & moi (Part One)"),
        ("A Life (Revised Edition)", "A Life (Revised Edition)"),
        ("Room (Apartment #9)", "Room (Apartment #9)"),
    ],
)
def test_calibre_search_title(title: str, search_title: str) -> None:
    library = Library()
    book = BookFile(library=library, title=title, book_id="123", author=library.author_factory("A"))

    query = urlencode({"q": search_title})
    assert f"[Search in Calibre](calibre://search/_?{query})" in book.content
    assert f"[{title}](https://www.goodreads.com/book/show/123)" in book.content


def test_book_file_initial_nonbook_content(book_markdown):
    library = Library()
    initial_author = "Author"
    author = library.author_factory(name=initial_author)
    initial_content = "Content"
    file_name = "123 - Title - Author.md"
    with pytest.raises(ParseError):
        BookFile(
            library=library,
            file_name=Path(file_name),
            book_id="123",
            title="Title",
            author=author,
            content=initial_content,
        )


def test_book_file_content_assign(book_markdown):
    library = Library()
    initial_author = "Author"
    author = library.author_factory(name=initial_author)
    file_name = Path("123 - Title - Author.md")
    book_id = "123"
    title = "Title"
    book_file = BookFile(
        library=library,
        file_name=file_name,
        book_id=book_id,
        title=title,
        author=author,
    )
    book_file.content = book_markdown
    assert book_file.author.name not in [initial_author, ""]
    assert f"[[{book_file.author.file_link}]]" in book_markdown
    assert book_file.book_id != book_id
    assert book_file.title != title
    assert book_file.file_name == file_name


def test_book_file_without_content(book_markdown):
    library = Library()
    initial_author = "Author"
    author = library.author_factory(name=initial_author)
    file_name = Path("123 - Title - Author.md")
    book_id = "123"
    title = "Title"
    book_file = BookFile(
        library=library,
        file_name=file_name,
        book_id=book_id,
        title=title,
        author=author,
    )
    assert book_file.author.name == initial_author
    assert book_file.file_name == file_name
    assert book_file.book_id == book_id
    assert book_file.title == title


def test_book_file_initial_book_content(book_markdown):
    library = Library()
    initial_author = "Author"
    author = library.author_factory(name=initial_author)
    content = book_markdown
    file_name = Path("123 - Title - Author.md")
    book_file = BookFile(
        library=library,
        content=content,
        book_id="123",
        title="Title",
        author=author,
        file_name=file_name,
    )
    assert book_file._file_name == file_name
    assert f"www.goodreads.com/book/show/{book_file.book_id}" in content
    assert f"[{book_file.title}]" in content
    assert f"[[{book_file.author.file_link}]]: " in content
    assert book_file.file_name == file_name
    assert book_file.content == content
    assert book_file.author.name not in [initial_author, ""]


def test_book_file_duplicate_name(book_markdown):
    """Test that the file name is changed if the file already exists.

    It should add the book id to the file name.
    """
    initial_author = "Author"
    library = Library()
    author = library.author_factory(name=initial_author)
    book_file = BookFile(
        library=library,
        folder=Path(),  # we mock the Path.exists anyway so it does not matter
        author=author,
        content=book_markdown,
        book_id="123",
        title="Title",
    )
    initial_filename = book_file.file_name
    assert book_file.book_id not in str(book_file.file_name)
    with (
        patch.object(goodreads_export.book_file.Path, "exists", return_value=True),
        patch.object(goodreads_export.book_file.Path, "open"),
    ):
        book_file.write()
    assert (renamed_filename := book_file.file_name) != initial_filename
    assert book_file.book_id in str(book_file.file_name)
    with (
        patch.object(goodreads_export.book_file.Path, "exists", return_value=True),
        patch.object(goodreads_export.book_file.Path, "open"),
    ):
        book_file.write()
    assert book_file.file_name == renamed_filename  # do not add book_id into the file name twice


def test_book_file_check():
    initial_author = "Author"
    library = Library()
    author = library.author_factory(name=initial_author)
    assert BookFile(
        library=library,
        folder=Path(),  # we mock the Path.exists anyway so it does not matter
        author=author,
        book_id="123",
        title="Title",
    ).check()


def test_review_regex_real_format():
    """Test that review regex can extract review from real production format."""
    from pathlib import Path

    test_file = Path("tests/resources/regex_test/Max Frei - Сказки старого Вильнюса.md")
    assert test_file.exists(), f"Test file not found: {test_file}"

    library = Library()
    author = library.author_factory(name="Max Frei")

    book_file = BookFile(
        library=library,
        folder=test_file.parent,
        file_name=test_file.name,
        content=test_file.read_text(encoding="utf8"),
        author=author,
    )

    # The review should be extracted correctly from the real format
    assert book_file.review is not None, f"Review should not be None, got: {book_file.review!r}"
    assert book_file.review.strip() == "Simple review text.", (
        f"Expected 'Simple review text.', got: {book_file.review!r}"
    )


def test_review_regex_extraction():
    """Test that review regex can extract review from actual markdown files."""
    from pathlib import Path

    test_file = Path(
        "tests/resources/update/existed/reviews/Pratchett Terry - Mort (Discworld @4; Death @1).md"
    )
    assert test_file.exists(), f"Test file not found: {test_file}"

    # Load the file and parse it
    library = Library()
    author = library.author_factory(name="Pratchett Terry")

    book_file = BookFile(
        library=library,
        folder=test_file.parent,
        file_name=test_file.name,
        content=test_file.read_text(encoding="utf8"),
        author=author,
    )

    # The review should be extracted correctly
    assert book_file.review is not None, "Review should not be None"
    assert book_file.review.strip() == "Fun.", f"Expected 'Fun.', got: {book_file.review!r}"


def test_review_regex_multiline_extraction():
    """Review regex should capture multi-line reviews (DOTALL behavior)."""
    library = Library()
    author = library.author_factory(name="Some Author")

    # Compose content similar to default book template with multi-line review
    content = (
        "[[Some Author]]: [Some Title](https://www.goodreads.com/book/show/12345)\n"
        "ISBN123 (ISBN13 456)\n"
        "\n"  # no series links, blank line before review
        "First line of review\n"
        "Second line of review\n"
        "\n"
        "[Search in Calibre](calibre://search/_?q=Some+Title)\n"
    )

    book_file = BookFile(
        library=library,
        folder=Path(),
        file_name=Path("Some Author - Some Title.md"),
        content=content,
        author=author,
    )

    assert book_file.review is not None, "Review should be parsed"
    assert book_file.review.strip() == "First line of review\nSecond line of review", (
        f"Unexpected review: {book_file.review!r}"
    )


CALIBRE_LINK = "[Search in Calibre](calibre://search/_?q=inside+review)"


@pytest.mark.parametrize("series_titles", [[], ["Discworld", "Death"]])
@pytest.mark.parametrize(
    "review",
    [
        "",
        f"Before the link.\n\n{CALIBRE_LINK}\n\nAfter the link.",
        f"{CALIBRE_LINK}\n\nAfter the link.",
        f"Before the link.\n\n{CALIBRE_LINK}",
        "Before.\n\n[Calibre](https://calibre-ebook.com/)\n\nAfter.",
        "Before.\n\nISBN 123\n\nAfter.",
        "[[Some note]]\n\n> Quote\n\n* One\n* Two",
    ],
)
def test_review_round_trip(review: str, series_titles: list[str]) -> None:
    library = Library()
    author = library.author_factory("A")
    content = BookFile(
        library=library,
        title="Title",
        book_id="123",
        author=author,
        review=review,
        series_titles=series_titles,
    ).content

    reloaded = BookFile(library=library, author=author, content=content)

    assert reloaded.review == review
    assert reloaded.series_titles == series_titles


@pytest.mark.parametrize(
    "title",
    [
        "Plain Title",
        "Unusual ] Title",
        "Unusual [ Title",
        "[Balanced] Title",
        "[Nested](https://example.com) Title",
        "Backslash \\ Title",
        "Escaped \\] Title",
        "Trailing backslash \\",
        "Unclosed ` Title",
        "M*A*S*H",
        "_Title_",
        "<b>Title</b>",
    ],
)
def test_title_link_round_trip(title: str) -> None:
    library = Library()
    author = library.author_factory("Jane Doe")
    content = BookFile(library=library, title=title, book_id="42", author=author).content

    rendered = MarkdownIt("commonmark").render(content)
    link = f'<a href="https://www.goodreads.com/book/show/42">{escape(title)}</a>'
    assert link in rendered
    assert '<a href="calibre://search/' in rendered

    assert BookFile(library=library, author=author, content=content).title == title


def test_unescaped_title_is_still_read() -> None:
    library = Library()
    content = "[[Jane Doe]]: [Unusual ] Title](https://www.goodreads.com/book/show/42)\n"
    assert BookFile(library=library, content=content).title == "Unusual ] Title"
