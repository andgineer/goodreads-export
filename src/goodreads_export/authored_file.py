"""Library object with author."""

from abc import ABC
from pathlib import Path
from re import Match
from typing import TYPE_CHECKING, Any, Optional

from goodreads_export.data_file import DataFile

if TYPE_CHECKING:
    from goodreads_export.library import AuthorFile


class AuthoredFile(DataFile, ABC):
    """Authored data file."""

    author: "AuthorFile"
    _author_span: tuple[int, int]

    def __init__(self, *, author: Optional["AuthorFile"] = None, **kwargs: Any) -> None:
        """Parse content if provided."""
        if author is not None:
            self.author = author
        super().__init__(**kwargs)

    def parse_author(self, match: Match[str], group: int) -> None:
        """Remember the exact link location, even if this name is an alias."""
        self.author = self.library.author_for_link(match[group])
        self._author_span = match.span(group)

    def prepare_rename(self, new_author: "AuthorFile") -> Path:
        """Update just the parsed link in memory. Return the original path for the move."""
        source = self.path
        start, end = self._author_span
        content = self.content
        self.author = new_author
        self._file_name = None  # to force re-rendering
        link = self.author.file_link
        self._content = content[:start] + link + content[end:]
        self._author_span = start, start + len(link)
        return source

    def target_taken(self, source: Path | None, targets: set[Path]) -> bool:
        """Account for both existing notes and moves that have not yet been written."""
        return self.path in targets or (self.path != source and self.path.exists())

    def reserve_destination(self, source: Path | None, targets: set[Path]) -> None:
        """Prevent overwriting another note when moving or creating files."""
        if self.target_taken(source, targets):
            raise ValueError(f"Conflicting note at {self.path}")
        targets.add(self.path)

    def save_renamed(self, source: Path) -> None:
        """The destination has already been checked, including any book ID suffix."""
        super().write()
        if self.path != source:
            source.unlink()
