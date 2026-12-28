# From Goodreads to Markdown

Write a review on Goodreads and find it in your [Obsidian](https://obsidian.md/)
vault after the next weekly import. Each book gets a Markdown note with a
Goodreads link, shelf and rating tags, and links to its author and series.

## Quick start

[Install uv](https://docs.astral.sh/uv/getting-started/installation/), then run

```sh
uv tool install goodreads-export
```

For a one-time CSV import, skip the schedule and [go to manual import](#import-a-csv).

### Schedule a weekly import

In a desktop terminal, switch to your vault or another folder where you keep
your notes. If your books folder already exists, skip `mkdir` and substitute its path
for `./books`.

```sh
mkdir books
goodreads-export schedule set ./books
```

Setup downloads Chromium automatically if needed. If a browser window opens,
sign in to Goodreads there and leave the command running.
Setup verifies access, installs the job and imports your library immediately.
Future runs reuse a dedicated browser profile outside your books folder.

If you run the CLI from a separate virtual environment, add `--venv` to
`schedule set` to use its executable for the weekly job.

The default is **Friday at 03:00 local time**. The job runs under your account
through launchd on macOS, a systemd user timer on Linux or Task Scheduler on
Windows. You can close the terminal and Obsidian after setup.

To switch to Tuesday evenings, run `schedule set` again. This replaces the
previous schedule and starts a fresh import. Repeat any `--config` or
`--builtin-name` option to keep your [template selection](#templates).

```sh
goodreads-export schedule set ./books --weekday Tue --time 18:30
goodreads-export schedule get
```

### Check or stop the schedule

| Command | What it does |
| --- | --- |
| `goodreads-export schedule get` | Show the folder, day, local time and any explicit template selection. |
| `goodreads-export status` | Check the last successful import and any problem, even offline. |
| `goodreads-export sync` | Import now using the saved settings. |
| `goodreads-export login` | Sign in again if needed and import immediately. |
| `goodreads-export schedule delete` | Remove the job and its runner. Keep the books and browser profile. |

If your session expires, a desktop notification prompts you to run
`goodreads-export login` when notifications are available. If `status` reports
HTTP 403, use the same command. Both setup and `login` retry in a visible
Chromium window if Goodreads blocks the background browser.

For monitoring, `status` returns exit code 1 if an import fails, if 25 minutes
pass without a successful import after the scheduled time, or if the
schedule is missing or unreadable. Use
`goodreads-export sync` to retry a failed or missed import.

## Import a CSV

On the [Goodreads export page](https://www.goodreads.com/review/import),
choose **Export Library** and download the CSV when it's ready. From the
download folder, import it into a new folder or point the command at an
existing folder in your vault.

```sh
mkdir books
goodreads-export import ./books -i goodreads_library_export.csv
```

Without `-i`, the command looks for `goodreads_library_export.csv` in the current directory.

## Browse your library

Open `reviews/` for books you've rated or reviewed and `toread/` for books
with neither a rating nor a review. Follow a link to a note in `authors/`
or to a series note alongside the books. In Obsidian, backlinks show the
other books that link to that author or series.

??? note "Book review in Obsidian"
    ![Equal Rites with links to its author and series](images/goodreads.png)

??? note "Author in Obsidian"
    ![Books and series by Terry Pratchett](images/goodreads-author.png)

??? note "Series in Obsidian"
    ![Hogfather and Mort in the Death series](images/goodreads-series.png)

Search for `#book/rating5` to find your five-star reads. **Search in Calibre**
looks up the title in your local [Calibre](https://calibre-ebook.com/) library
with the Goodreads series name and number removed.

## What changes on the next import?

Both import methods read the book ID from the Goodreads link in each note.
Keep these links intact so the importer can recognize books even after you
rename their files.

The importer adds new books and recreates a book note when its review text
differs from Goodreads. Changing only a rating or shelf won't refresh the note.
Removing a book from Goodreads leaves its local note in place unless you use `--prune`.

!!! warning "Keep personal notes in separate files"
    Recreating a book note replaces the entire file, including local edits.
    Link to it from a separate note for thoughts you want to keep.

### Delete books you removed from Goodreads {#prune}

Add `--prune` to a manual import to clean up after removing books from Goodreads:

```sh
goodreads-export sync --prune
goodreads-export import ./books -i goodreads_library_export.csv --prune
```

Use `sync` if you've set up weekly imports, or `import` if you have a CSV.
After importing, the command **permanently deletes** the note of a book missing from the export if:

- it's in `toread/`, has the `#book/to-read` tag, and has no rating or review;
- or it's another edition of a book in the export, with the same author and review.

All other notes stay, including books you read and later removed from Goodreads.
Author and series notes stay too. The command lists every file it deletes.
Weekly scheduled imports never delete books.

The importer doesn't refresh a note when only its shelf or rating changes. If you
finished a to-read book without reviewing it and then removed it from Goodreads,
its note may still look unread and be deleted.

### Merge author names

The importer reduces repeated spaces inside new author names to one. If an existing
author or alias matches exactly, or only one matches after collapsing spaces, new
books link to that page. Spacing alone never renames existing notes.

If you have books by the same author under different spellings, copy the
Goodreads links from the other author notes into the one you want to keep.
If a note already lists several names, copy all of its links.
Put your preferred name first. The next import updates book and series links
and deletes the redundant author files. Copy any personal text you need before
merging.

You can keep the old note and put the new spelling first. For example, if
`Old.md` lists `Preferred` and `Old`, and `Preferred.md` lists only `Preferred`,
the importer keeps `Old.md` and its contents. Book and series filenames start
with `Preferred`, but their author links still point to `Old.md`.
If two notes list the same names or neither includes all the names, the
importer stops so you can choose which note to keep. If two books would
have the same filename, the importer appends the book ID to distinguish them.
If two series notes would share a path, it stops and reports the conflict.

To merge immediately without downloading an export, run `goodreads-export merge ./books`.

## Templates

To customize the [Jinja templates](https://jinja.palletsprojects.com/),
create a `templates` folder inside your books folder using its absolute path.
Edit the files, then check that the importer can read the resulting notes.

```sh
goodreads-export configure --config /path/to/books/templates
goodreads-export check /path/to/books
```

`book.jinja`, `author.jinja` and `series.jinja` define filenames and note content.
`regex.toml` defines how the importer reads them back.

By default, `import`, `schedule set`, `check` and `merge` look in the books folder's
`templates/` directory, then fall back to built-in templates. Use `--config`
(`-c`) to select another folder or `--builtin-name` to select a built-in set.
Relative paths for these commands start in the books folder.

Running `goodreads-export configure` without a path writes to the application's
config directory. Pass the printed path with `--config` to use those templates.

Run `configure` again with the same path to update unmodified templates.
For files it detects as modified, it saves new versions alongside them with
a `.latest` suffix. Review those changes before applying them. To switch sets,
use `--builtin-name` with `--force` (`-f`). **This overwrites local customizations.**
