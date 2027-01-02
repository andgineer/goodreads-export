# Templates

Templates let users shape their notes without changing the program. Because the notes are also the
database, a template set has to work in both directions.

## Decisions

- **A template set is a rendering and the patterns to read it back.** The two are kept together and
  must agree. A consistency check renders sample notes and parses them again.
- **Several patterns may exist for one kind of note.** They let the importer read notes written by
  earlier versions of a template, so changing a template does not require converting the library.
- **A review is read back whole**, even if it contains text that looks like the rest of the note, such
  as a Calibre link. Otherwise every import would see a changed review and recreate the note.
- **Any book title gives a working link that shows the title unchanged.** Markdown characters in the
  title are escaped in the note and decoded when it is read back.
- **The Goodreads link with the book ID is mandatory** in book notes. Without it the importer cannot
  recognize the book.
- Built-in sets ship with the package. A custom set is a folder with the same files.

## Which set is used

1. The set the user names explicitly, either a folder or a built-in. Naming both is an error.
2. Otherwise, the templates folder inside the books folder.
3. Otherwise, the default built-in set.

Scheduled imports save an explicit choice at setup and reuse it on every run.

## Updating customized templates

The program remembers the state in which it last wrote each template, so it can tell user edits from
untouched files.

- Untouched files are updated in place.
- Edited files are never overwritten. The new version is saved alongside for the user to review.
- Switching to another built-in set, or discarding edits, requires an explicit force option.
