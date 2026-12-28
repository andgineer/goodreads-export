"""Library of books."""

import os
import re
from pathlib import Path

from goodreads_export.author_file import AuthorFile
from goodreads_export.book_file import BookFile, strip_series
from goodreads_export.data_file import ParseError
from goodreads_export.goodreads_book import Book, GoodreadsBooks
from goodreads_export.log import Log
from goodreads_export.series_file import SeriesFile
from goodreads_export.stat import Stat
from goodreads_export.templates import TemplateSet, TemplatesLoader

SUBFOLDERS = {
    "toread": "toread",  # for books without review and rating - supposedly this is from to-read
    "reviews": "reviews",  # all other books
    "authors": "authors",  # book authors
}

BOOKS_SUBFOLDERS = [SUBFOLDERS["reviews"], SUBFOLDERS["toread"]]

TO_READ_TAG = re.compile(r"#book/to-read(?![\w/-])")
RATING_TAG = re.compile(r"#book/rating\d")
VOLUME_NUMBER = re.compile(r"#(\d+(?:\.\d+)?)")
# Shorter reviews ("Great!") can be the same for different books of one author.
MIN_DISTINCTIVE_REVIEW_LENGTH = 100


def normalize_author(name: str) -> str:
    """Collapse repeated spaces inside an exported author name."""
    return re.sub(r"(?<=\S) {2,}(?=\S)", " ", name)


def normalize_review(review: str | None) -> str:
    """Normalize review text by removing extra whitespace and standardizing escaping."""
    if not review:
        return ""
    # Remove extra whitespace, normalize line breaks, and handle escaping
    lines = []
    for raw_line in review.splitlines():
        cleaned_line = raw_line.strip()
        cleaned_line = cleaned_line.replace(r"\.", ".")  # Remove escaping
        if cleaned_line := cleaned_line.replace("\\", ""):
            lines.append(cleaned_line)
    return "\n".join(lines)


def is_unread(book: BookFile) -> bool:
    """Return True only if the file proves the book was never read.

    The `toread` folder is not a proof: it also holds read books without rating and review.
    """
    return (
        book.folder is not None
        and book.folder.name == SUBFOLDERS["toread"]
        and book.review == ""
        and TO_READ_TAG.search(book.content) is not None
        and RATING_TAG.search(book.content) is None
    )


def is_same_book(title: str, other_title: str, review: str) -> bool:
    """Return True if books of one author with the same `review` are editions of one book."""
    volume = VOLUME_NUMBER.search(title)
    other_volume = VOLUME_NUMBER.search(other_title)
    if volume and other_volume and volume[1] != other_volume[1]:
        return False
    return (
        len(review) >= MIN_DISTINCTIVE_REVIEW_LENGTH
        or strip_series(title).casefold() == strip_series(other_title).casefold()
    )


class Library:
    """Books and authors."""

    def __init__(
        self,
        folder: Path | None = None,
        log: Log | None = None,
        templates: TemplateSet | None = None,
    ) -> None:
        """Load books from folder if specified.

        Without `folder` is fully functional host for book objects except saving to files.
        That mode is convenient for templates utilization and for tests.

        if `templates` is not provided, builtin templates will be used.
        """
        self.stat = Stat()
        self.folder = folder
        self.log = log or Log()
        self.templates = templates or TemplatesLoader().load_builtin()

        self.books: dict[str, BookFile] = {}
        self.authors: dict[str, AuthorFile] = {}
        # A name can point to only one page, but several files can have the same first link.
        self._author_pages: dict[str, AuthorFile] = {}
        if folder is not None:
            self.authors = self.load_authors(folder / SUBFOLDERS["authors"])
            for books_subfolder in BOOKS_SUBFOLDERS:
                self.load_series(folder / books_subfolder, self.authors)
            for books_subfolder in BOOKS_SUBFOLDERS:
                self.books |= self.load_books(folder / books_subfolder)

    def _author_merges(self) -> dict[AuthorFile, list[AuthorFile]]:
        """Find unambiguous keepers before changing any files."""
        owners: dict[str, AuthorFile] = {}
        merges: dict[AuthorFile, list[AuthorFile]] = {}
        # The user copies *all* links to the page to keep. Visit it before its subsets
        # so even a previously merged page goes straight to its final destination.
        pages = self._author_pages.values()
        for page in sorted(pages, key=lambda p: len(set(p.names)), reverse=True):
            names = set(page.names)
            keeper = next((owners[name] for name in page.names if name in owners), None)
            if keeper is None:
                owners.update(dict.fromkeys(names, page))
                continue
            if not names < set(keeper.names):
                raise ValueError(
                    f"Conflicting author pages: {page.file_name} and {keeper.file_name}. "
                    "List all names on just one page before merging.",
                )
            merges.setdefault(keeper, []).append(page)
        return merges

    def merge_author_names(self) -> None:
        """Replace all author names (translations, misspellings) with `primary` name.

        To use this feature, list all author name links in one file by copying them
        from other author files.
        The name from the first link will serve as the `primary` name.

        Book and series filenames use the primary name. Their links target the
        page with all the names, even if that page still has its original filename.
        """
        for keeper, others in self._author_merges().items():
            keeper.merge(*others)
            self.authors.update(dict.fromkeys(keeper.names, keeper))
            self.stat.authors_renamed += len(others)
            for other in others:
                self.log.debug(f"Merged author page {other.file_name} into {keeper.file_name}")
                del self._author_pages[other.file_link]

    def _import_author_names(self) -> dict[str, str]:
        """Keep exact spellings and aliases, and reuse unambiguous older author pages."""
        names = {name: author.name for name, author in self.authors.items()}
        variants: dict[str, set[str]] = {}
        for name, primary in names.items():
            variants.setdefault(normalize_author(name), set()).add(primary)
        for name, matches in variants.items():
            if len(matches) == 1:
                names.setdefault(name, next(iter(matches)))
        return names

    def dump(self, books: GoodreadsBooks) -> None:  # noqa: C901
        """Save `books` to the library folder."""
        assert self.folder is not None, "Cannot save books to None folder"
        for subfolder in SUBFOLDERS.values():
            os.makedirs(self.folder / subfolder, exist_ok=True)

        reviews_bar_title = "Review"
        authors_bar_title = "Author"
        self.log.open_progress(reviews_bar_title, "books", len(books))
        self.log.open_progress(
            authors_bar_title,
            "authors",
            bar_format="{desc}: {n_fmt}",
        )

        diff_traced = False
        author_names = self._import_author_names()
        for book in books:
            self.log.progress(reviews_bar_title)
            self.log.progress_description(reviews_bar_title, f"{book.title}")
            name = book.author if book.author in author_names else normalize_author(book.author)
            book.author = author_names.get(name, name)
            if self.stat.register_author(book.author):
                self.log.progress(authors_bar_title)

            need_book_update = False
            if book.book_id in self.books:
                existing_book = self.books[book.book_id]
                if normalize_review(existing_book.review) != normalize_review(
                    book.review,
                ):
                    self.log.info(
                        f"Review changed for book '{book.title}', recreating file",
                    )
                    if not diff_traced:
                        self.log.info(
                            f"Old review:\n{existing_book.review}===\n"
                            f"New review:\n{book.review}===",
                        )
                        diff_traced = True
                    self.stat.books_changed += 1
                    existing_book.delete_file()
                    need_book_update = True

            if book.book_id not in self.books or need_book_update:
                if book.author not in self.authors:
                    self.authors[book.author] = self.create_author_file(book)
                    self.stat.authors_added += 1
                    self.log.progress_description(
                        authors_bar_title,
                        f"Added author `{book.author}`",
                    )
                added_file_path = self.create_book_file(book)
                if not need_book_update:
                    self.stat.books_added += 1
                self.log.debug(f"Saved book `{book.title}` to file {added_file_path} ")
        self.log.close_progress()

    def prune(self, books: GoodreadsBooks) -> None:
        """Delete unread books and duplicated editions that are absent from `books`.

        Call after `dump`, which replaces author names in `books` with the primary ones.
        """
        exported_ids = {book.book_id for book in books}
        if self.books and self.books.keys().isdisjoint(exported_ids):
            raise ValueError(
                "Nothing deleted: the Goodreads export has no books from this folder.",
            )
        exported_titles: dict[tuple[str, str], list[str]] = {}
        for book in books:
            if review := normalize_review(book.review):
                exported_titles.setdefault((book.author, review), []).append(book.title)

        for book_id, book_file in list(self.books.items()):
            if book_id in exported_ids:
                continue
            review = normalize_review(book_file.review)
            if is_unread(book_file):
                reason = "to-read"
            elif any(
                is_same_book(book_file.title or "", title, review)
                for title in exported_titles.get((book_file.author.name, review), [])
            ):
                reason = "duplicate"
            else:
                continue
            book_file.delete_file()
            del self.books[book_id]
            self.stat.books_deleted += 1
            self.log.info(f"Deleted {reason} book file {book_file.path}")

    def create_book_file(self, book: Book) -> str:
        """Create book file.

        Return the filename.
        """
        assert self.folder is not None, "Cannot save books to None folder"

        if book.review == "" and book.rating == 0:
            subfolder = SUBFOLDERS["toread"]
        else:
            subfolder = SUBFOLDERS["reviews"]

        book_file = BookFile(
            library=self,
            title=book.title,
            folder=self.folder / subfolder,
            tags=book.tags,
            author=self.author_factory(book.author),
            book_id=book.book_id,
            rating=book.rating,
            isbn=book.isbn,
            isbn13=book.isbn13,
            series_titles=book.series,
            review=book.review,
        )
        book_file.create_series_files()
        book_file.write()
        return os.path.join(subfolder, book_file.file_name)

    def create_author_file(self, book: Book) -> AuthorFile:
        """Create author file if id does not exist.

        Do not change already existed file.

        Return True if author file was added, False otherwise
        """
        assert self.folder is not None, "Cannot save author to None folder"
        author_file = AuthorFile(
            library=self,
            name=book.author,
            folder=self.folder / SUBFOLDERS["authors"],
        )
        if not author_file.path.is_file():
            author_file.write()
        return author_file

    def author_for_link(self, link: str) -> AuthorFile:
        """A note links to a filename, which may differ from every listed name."""
        return self._author_pages.get(link) or self.author_factory(link)

    def author_factory(self, name: str) -> AuthorFile:
        """Get author object by name.

        Produce author objects for books and series objects.
        Store already created objects in self.authors.
        """
        if name not in self.authors:
            if self.folder is None:
                return AuthorFile(library=self, name=name)
            self.log.info(f"Creating author '{name}' ")
            self.authors[name] = AuthorFile(
                library=self,
                name=name,
                folder=self.folder / SUBFOLDERS["authors"],
            )
            self.authors[name].write()
        return self.authors[name]

    def book_file_mask(self) -> str:
        """Return Book file mask."""
        dummy_author = AuthorFile(library=self, name="author")
        dummy_book = BookFile(library=self, author=dummy_author, title="title")
        return f"*{dummy_book.file_name.suffix}"

    def author_file_mask(self) -> str:
        """Return Author file mask."""
        dummy_author = AuthorFile(library=self, name="author")
        return f"*{dummy_author.file_name.suffix}"

    def series_file_mask(self) -> str:
        """Return Book file mask."""
        dummy_author = AuthorFile(library=self, name="author")
        dummy_series = SeriesFile(library=self, author=dummy_author, title="title")
        return f"*{dummy_series.file_name.suffix}"

    def is_series_file_name(self, file_name: Path) -> bool:
        """Return True if file_name is series file name."""
        dummy_author = AuthorFile(library=self, name="author")
        dummy_series = SeriesFile(library=self, author=dummy_author, title="title")
        return dummy_series.is_file_name(file_name)

    def load_series(self, folder: Path, authors: dict[str, AuthorFile]) -> None:
        """Load existed series.

        Add them to authors.
        Could add series with the same title to the same author if they are in different files.
        """
        dummy_author = AuthorFile(library=Library(), name="author", folder=folder)
        dummy_series = SeriesFile(library=Library(), author=dummy_author, title="title")
        for file_name in folder.glob(self.series_file_mask()):
            if dummy_series.is_file_name(file_name):
                try:
                    series = SeriesFile(
                        library=self,
                        folder=folder,
                        file_name=Path(file_name.name),
                        content=file_name.read_text(encoding="utf8"),
                    )
                except ParseError:
                    self.log.info(f"Series file {file_name} has no author name")
                    continue
                if series.author.name not in authors:
                    self.log.info(
                        f"Series file {file_name} has author without author file",
                    )
                    continue
                series.author.series.append(series)
                self.stat.series_added += 1

    def load_books(self, folder: Path) -> dict[str, BookFile]:
        """Load existed books.

        Look for goodreads book ID inside files.
        Return {id: BookFile} for files with book ID, ignore other files.
        This way we ignore "- series" files and unknown files.
        """
        books: dict[str, BookFile] = {}
        for file_name in folder.glob(self.book_file_mask()):
            try:
                book = BookFile(  # also create author file if not yet existed
                    library=self,
                    folder=folder,
                    file_name=Path(file_name.name),
                    content=file_name.read_text(encoding="utf8"),
                )
                assert book.book_id is not None, "Book ID is None for file {file_name}"
                if book.book_id in books:
                    raise ValueError(
                        f"Duplicate book ID {book.book_id} in {file_name} "
                        f"and {books[book.book_id].file_name}",
                    )
                books[book.book_id] = book
                book.author.books.append(book)
            except ParseError:
                if not self.is_series_file_name(file_name):
                    self.stat.skipped_unknown_files += 1
        return books

    def load_authors(self, folder: Path) -> dict[str, AuthorFile]:
        """Load existed authors.

        Return loaded authors
        """
        authors: dict[str, AuthorFile] = {}
        pages: dict[str, AuthorFile] = {}
        for file_name in folder.glob(self.author_file_mask()):
            author = AuthorFile(
                library=self,
                folder=folder,
                file_name=Path(file_name.name),
                name=file_name.stem,  # will be replaced by parsing file content
                content=file_name.read_text(encoding="utf8"),
            )
            if author.names:  # parse succeeded
                link = author.file_link
                if link in pages:
                    raise ValueError(f"Multiple author pages have the same link: {link}")
                pages[link] = author
                authors[author.name] = author
                for name in author.names:
                    if name not in authors:  # do not overwrite if pointed to primary file
                        authors[name] = author
            else:
                self.stat.skipped_unknown_files += 1
        self._author_pages = pages
        return authors

    def check_templates(self) -> None:
        """Check templates and regexes."""
        author_name = "Jules Verne"
        book_id = "54479"
        title = "Around the World in Eighty Days"
        tags = ["#adventure", "#classics", "#fiction", "#novel", "#travel"]
        series_titles = ["Voyages extraordinaires"]
        review = "This is a review\nin two lines"
        author = AuthorFile(library=self, name=author_name)
        author.check()
        BookFile(
            library=self,
            book_id=book_id,
            title=title,
            author=author,
            tags=tags,
            series_titles=series_titles,
            review=review,
            rating=5,
        ).check()
        title = "title"
        SeriesFile(library=self, title=title, author=author).check()
