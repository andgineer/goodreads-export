# Architecture

goodreads-export is a one-way importer: Goodreads is where the user writes, and a folder of
Markdown files is where they read, link and search. Nothing is ever sent back to Goodreads
apart from the request to generate an export.

## Decisions

- **The Markdown folder is the database.** There is no separate index or cache of imported books.
  Every run reads the existing files and compares them with the export, so the folder can be
  moved, synced, restored from a backup or edited without breaking anything.
- **The Goodreads export CSV is the only source of book data.** Goodreads offers no usable public
  API, and the export contains the whole library, so each import is a full comparison and can be
  repeated safely.
- **One import path.** A manual CSV import and the scheduled download end in the same import code.
  Downloading is only a way to obtain the CSV.
- **Presentation belongs to templates.** The core knows about books, authors and series. File
  names, links and note content are defined by a replaceable template set.
- **Local and per-user.** No server, no account and no stored Goodreads password. The user signs in
  on the Goodreads site itself.

## Data flow

1. Obtain an export, from a file given by the user or by a browser download.
2. Validate and parse it into books.
3. Load the existing authors, series and books from the folder.
4. Merge author name variants.
5. Add new books and refresh those whose review changed.
6. If the user asked for it, delete leftovers of books removed from Goodreads.

## Parts

| Part | Responsibility | Spec |
| --- | --- | --- |
| Library | Reconcile the export with the Markdown folder | [library.md](library.md) |
| Templates | Render notes and read them back | [templates.md](templates.md) |
| Scheduled import | Download a fresh export weekly and report health | [scheduled-goodreads-import.md](scheduled-goodreads-import.md) |

The [Obsidian plugin](obsidian-plugin.md) lives in its own repository. It is a caller of the command
line: it discovers the program and drives the schedule, and contains no import logic.

The library does not know where the export came from, and the scheduler does not know how notes are
written. The command line connects them.

## Output

Progress bars are for people at a terminal. When output goes to a file, only the summary, real
changes and errors are printed, so a job log shows what happened at a glance.
