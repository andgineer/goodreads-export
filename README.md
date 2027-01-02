[![Build Status](https://github.com/andgineer/goodreads-export/workflows/Test/badge.svg)](https://github.com/andgineer/goodreads-export/actions)
[![Coverage](https://raw.githubusercontent.com/andgineer/goodreads-export/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/andgineer/goodreads-export/blob/python-coverage-comment-action-data/htmlcov/index.html)
# goodreads-export

**Write your reviews on Goodreads. Find them in Obsidian.**

Choose a folder in your [Obsidian](https://obsidian.md/) vault or anywhere you
keep Markdown notes. goodreads-export imports your library now, then brings in
new books and revised reviews every week.

**Use Obsidian? [Install the plugin](https://andgineer.github.io/goodreads-export/obsidian-plugin/)**
in three steps, no terminal needed. ([Plugin on GitHub](https://github.com/andgineer/goodreads-export-obsidian))

<table>
<tr>
<td align="center" valign="top"><sub><b>A review with shelf and rating tags</b></sub><br/>
<img src="https://raw.githubusercontent.com/andgineer/goodreads-export/main/docs/src/en/images/goodreads.png" width="400" alt="Equal Rites with links to Discworld and Witches"/></td>
<td align="center" valign="top" rowspan="2"><sub><b>Books and series by the same author</b></sub><br/>
<img src="https://raw.githubusercontent.com/andgineer/goodreads-export/main/docs/src/en/images/goodreads-author.png" width="460" alt="Backlinks to Terry Pratchett in Obsidian"/></td>
</tr>
<tr>
<td align="center" valign="top"><sub><b>Other books in a series</b></sub><br/>
<img src="https://raw.githubusercontent.com/andgineer/goodreads-export/main/docs/src/en/images/goodreads-series.png" width="400" alt="Hogfather and Mort linked to the Death series"/></td>
</tr>
</table>

* **Automate the weekly import.** Sign in when prompted. Your computer
  handles the next export, even with Obsidian closed.
* **Rediscover your books.** Follow a link from *Equal Rites* to Terry
  Pratchett and see which of his books are on your shelves. Find all your
  five-star reads with `#book/rating5`.
* **Find your copy.** Jump back to Goodreads or search your local
  [Calibre](https://calibre-ebook.com/) library by title. The search link
  leaves out series names and numbers.
* **Make the notes your own.** Customize the Markdown with Jinja templates
  and bring different spellings of an author's name together on one page.

**Prefer the command line?** Install with [uv](https://docs.astral.sh/uv/getting-started/installation/)
and point the schedule at an existing books folder.

```sh
uv tool install goodreads-export
goodreads-export schedule set ./books
```

[Set up weekly imports](https://andgineer.github.io/goodreads-export/#quick-start) ·
[Import a CSV](https://andgineer.github.io/goodreads-export/#import-a-csv) ·
[Documentation](https://andgineer.github.io/goodreads-export/)

## Under the hood

**Is this week's export ready?** Goodreads can reuse last week's download
URL and show the link before the file is ready. The importer waits for
generation to finish, compares the link and timestamp with the previous
export, then checks that the file is available.

**Finding one edit in 700 reviews.** What started as a one-time move of
over 700 reviews to Obsidian now runs every week. The Markdown files
themselves serve as the index. A book's Goodreads ID survives a filename
change, and normalizing whitespace and Markdown escapes keeps small
formatting differences from triggering a rewrite.

<details>
<summary><b>Contributing</b></summary>

```bash
. ./activate.sh
pre-commit install
pre-commit run -a
pytest -q
make docs    # Preview the documentation
make help    # List available targets
```

[Repository guidelines](AGENTS.md) ·
[Codecov](https://app.codecov.io/gh/andgineer/goodreads-export/tree/main/src%2Fgoodreads_export) ·
[Coveralls](https://coveralls.io/github/andgineer/goodreads-export)

</details>
