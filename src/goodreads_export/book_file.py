"""Book's object."""

import re
import urllib.parse
from pathlib import Path
from typing import TYPE_CHECKING, Any

from goodreads_export.authored_file import AuthoredFile
from goodreads_export.data_file import ParseError
from goodreads_export.series_file import SeriesFile
from goodreads_export.templates import BookTemplate


def strip_series(title: str) -> str:
    """Return the title without a trailing Goodreads series annotation."""
    return re.sub(r"\s*\([^()]+,\s*#\d+(?:\.\d+)?\)\s*$", "", title) or title


class BookFile(AuthoredFile):  # pylint: disable=too-many-instance-attributes
    """Book's object."""

    title: str | None
    book_id: str | None
    tags: list[str]
    rating: int | None
    isbn: int | None
    isbn13: int | None
    review: str | None
    series_titles: list[str]
    _written_path: Path | None = None

    if TYPE_CHECKING:
        # Workaround for mypy bug in property descending thru abstract class
        file_name: Path

    def __init__(  # noqa: PLR0913
        self,
        *,
        title: str | None = None,
        book_id: str | None = None,
        tags: list[str] | None = None,
        rating: int | None = None,
        isbn: int | None = None,
        isbn13: int | None = None,
        review: str | None = None,
        series_titles: list[str] | None = None,
        **kwargs: Any,
    ) -> None:
        """Set fields from args. Rewrite them from content if provided."""
        self.title = title
        self.book_id = book_id
        self.tags = tags or []
        self.rating = rating
        self.isbn = isbn
        self.isbn13 = isbn13
        self.review = review
        self.series_titles = series_titles or []
        super().__init__(**kwargs)

    def _get_template(self) -> BookTemplate:
        """Template."""
        return self.library.templates.book

    def _get_template_context(self) -> dict[str, Any]:
        """Template context."""
        return {
            "book": self,
            "author": self.author,
            "urlencode": urllib.parse.urlencode,
        }

    def parse(self) -> None:
        """Parse file content."""
        assert self._content is not None, "Cannot parse None content"
        self.series_titles = []
        if book_regex := self._get_template().goodreads_link_regexes.choose_regex(
            self._content,
        ):
            link_match = book_regex.compiled.search(self._content)
            assert link_match is not None, (
                "impossible happened: after successful `search` in "
                "`choose_regex` got `None` for search with same params"
            )
            self.book_id = link_match[book_regex.book_id_group]
            self.title = link_match[book_regex.title_group]
            self.parse_author(link_match, book_regex.author_group)
        else:
            raise ParseError(
                f"Cannot extract book information from file content:\n{self._content}",
            )
        if series_regex := self._get_template().series_regexes.choose_regex(
            self._content,
        ):
            self.series_titles = [
                series_match[series_regex.series_group]
                for series_match in series_regex.compiled.finditer(self._content)
            ]
        if review_regex := self._get_template().review_regexes.choose_regex(
            self._content,
        ):
            if review_match := review_regex.compiled.search(self._content):
                self.review = review_match[review_regex.review_group].strip()
            else:
                self.review = ""

    def update_series_links(self, links: dict[str, str]) -> None:
        """Only change links to series files that were actually moved."""
        for old, new in links.items():
            if old != new:
                self._content = self.content.replace(f"[[{old}]]", f"[[{new}]]")

    def reserve_destination(self, source: Path | None, targets: set[Path]) -> None:
        """Disambiguate two books that map to the same filename."""
        if self.target_taken(source, targets):
            self.file_name = Path(
                f"{self.file_name.with_suffix('')} - {self.book_id}{self.file_name.suffix}",
            )
        super().reserve_destination(source, targets)

    def write(self) -> None:
        """Only reuse a path already written by this book. The title may contain the ID."""
        assert self.folder is not None, "Cannot write to None folder"
        assert self.book_id is not None, "Cannot write book not knowing its ID"

        self.reserve_destination(self._written_path, set())
        super().write()
        self._written_path = self.path

    def create_series_files(self) -> dict[str, Path]:
        """Create series files if they do not exist.

        Do not change already existed files.
        Return created series files {series name: series file path}
        """
        created_series_files = {}
        for series in self.series:
            if not series.path.is_file():
                series.write()
                created_series_files[series.title] = series.path
        return created_series_files

    def check(self) -> bool:
        """Check regexps for the template.

        Create file from fields and after that parse it and compare parsed values
        with the initial fields
        """
        return self.check_regexes(
            {
                "Book ID": {"value": lambda: self.book_id},
                "Book title": {"value": lambda: self.title},
                "Author name": {"value": lambda: self.author.name},
                "Series": {
                    "value": lambda: self.series_titles,
                    "regex": self._get_template().series_regexes[0].regex,
                },
            },
            self._get_template().goodreads_link_regexes[0].regex,
        )

    @property
    def title_without_series(self) -> str:
        """Return the title without a trailing Goodreads series annotation."""
        return strip_series(self.title or "")

    @property
    def series(self) -> list[SeriesFile]:
        """List of series objects constructed from series_names."""
        return [
            SeriesFile(
                library=self.library,
                folder=self.folder,
                title=title,
                author=self.author,
            )
            for title in self.series_titles
        ]
