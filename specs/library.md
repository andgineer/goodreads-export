# Library import rules

The folder belongs to the user. The importer adds to it freely, replaces a note only when the
review itself changed, and deletes only in the cases listed here.

## Identity

A book is identified by its Goodreads ID, taken from the Goodreads link inside the note. File names
carry no meaning for matching, so the user can rename notes. Two notes with the same ID are an
error, because the importer could not tell which one to update.

Files that are not recognized as notes are counted, reported and left alone.

## Where notes go

- A book with a rating or a review goes to the reviews folder.
- A book with neither goes to the to-read folder. This is an approximation: a finished book without
  a rating or review also lands there, so **the folder alone never proves that a book is unread**.
- Each author has a page. Series pages live beside the books.

File names avoid characters that cloud drives and common file systems reject.

## Updating

- A new book gets a note, plus author and series pages if they do not exist yet.
- A note is recreated when its review text differs from Goodreads. Differences in whitespace and
  Markdown escaping do not count, otherwise formatting noise would rewrite the library every week.
- A change of only the rating, shelf or title does not refresh the note.
- Recreating a note replaces the whole file. Personal notes belong in separate files.
- Importing the same export twice changes nothing the second time.

## Author names

Goodreads lists the same author under different spellings and translations. The author page is where
the user resolves this: all names listed on one page are the same person, and the first is the
primary one.

- Repeated spaces inside new author names collapse to one. Exact names and aliases take priority.
  If only one existing author matches after collapsing spaces, keep that page and its spelling.
  Spacing alone never renames or merges existing notes.
- Keep the author page containing all the names, even if its first name also appears first on
  another page. Each redundant page must list a strict subset of the names on the kept page.
  If no single page identifies which one to keep, stop before deleting any author pages.
- Keep that page's filename and contents. Book and series filenames use the primary name,
  while their links must resolve to the actual files. Leave other text unchanged.
- Check destination paths before moving a group's notes. Disambiguate same-title books by ID
  and stop if another note still occupies the destination.
- Goodreads keeps sending the old spelling, so every import translates it silently. Only merges of
  existing author pages are reported as renames.

## Books removed from Goodreads

By default their notes stay. Deletion happens only on explicit request, for a book missing from the
export that is one of:

- **Unread:** in the to-read folder, tagged to-read, with no rating and no review.
- **A duplicate edition:** the export has a book by the same author with the same review. Different
  volume numbers rule this out, and a short review also requires the same title, since "Great!" can
  describe several books.

Any other book may have been read and is kept. When the evidence is missing, for example because a
custom template omits tags, the note is kept.

Further safeguards:

- Scheduled imports never delete book notes. An incomplete export must not be able to remove
  anything unattended.
- If the export shares no books with the folder, deletion is refused: it is probably the wrong
  export or the wrong folder.
- Every deleted file is listed. Author and series pages stay.

Known limit: because a shelf or rating change alone does not refresh a note, a book finished without
a review and later removed from Goodreads can still look unread.
