# Repository Guidelines

Python CLI that turns a Goodreads library export into linked Markdown notes for Obsidian.

`CLAUDE.md` is a symlink to this file. Edit only `AGENTS.md`.

## Specs

Read the relevant spec before changing behavior, and update it when a decision changes.

- [specs/architecture.md](specs/architecture.md): overall design and data flow
- [specs/library.md](specs/library.md): matching, updating, author merging and deletion rules
- [specs/templates.md](specs/templates.md): template sets and customization
- [specs/scheduled-goodreads-import.md](specs/scheduled-goodreads-import.md): weekly download and health
- [specs/obsidian-plugin.md](specs/obsidian-plugin.md): the Obsidian plugin, which has its own repository

Specs hold architectural decisions and business rules for the current state only. No function
signatures, field names or change history: the code is the source of truth for details, and git for
history.

## Project structure

- `src/goodreads_export/`: the package. The CLI and the `goodreads-export` entry point are in `main.py`.
- `tests/`: shared fixtures in `conftest.py`, sample data in `resources/`.
- `docs/src/en/` and `docs/src/ru/`: user documentation (MkDocs). Keep both languages in step.
- `scripts/`: maintenance scripts, mostly run through `make`.

## Commands

Activate the virtual environment before running anything. The script must be sourced, and it
creates the environment with uv on first use:

```bash
source ./activate.sh
```

| Task | Command |
| --- | --- |
| Run all tests, including doctests | `pytest` |
| Run one test file | `pytest tests/test_library.py` |
| Lint, format and type-check | `pre-commit run --all-files` |
| Install the commit hooks | `pre-commit install` |
| Sync the environment with `uv.lock` | `uv sync --frozen --python .venv` |
| Upgrade `uv.lock`, the environment and hooks | `make reqs` |
| Refresh test resources | `make refresh` |
| Preview the docs | `make docs` or `make docs ru` |
| Show the version | `make version` |
| Release the current commit | `make ver-bug`, `make ver-feature` or `make ver-release` (`DRY_RUN=1` only previews) |
| List all targets | `make help` |

**Always check code with `pre-commit run --all-files`. Never run ruff or mypy directly.** It skips
untracked files, so `git add` new ones first.

## Dependencies

`pyproject.toml` declares dependencies: runtime ones in `project.dependencies`, development tools in
the `dev` group. `uv.lock` pins them for local work and CI. After editing dependencies run `uv lock`
and sync the environment, and commit both files.

## Code style

- Python 3.11+, type hints throughout, line length 100. Ruff and MyPy settings are enforced by
  pre-commit.
- CI tests Linux, macOS and Windows. Avoid platform-specific paths, encodings and environments.

## Tests

- Put tests in `tests/test_*.py`, close to the module they cover.
- Keep coverage stable or rising.
- Never commit a personal Goodreads export. Use synthetic data.

## Commits and pull requests

- Short imperative messages ("Add X", "Fix Y"). Reference issues when there are any.
- Describe CLI and documentation changes in the pull request, and update tests and docs with the code.

## Releases

The Git tag `vX.Y.Z` is the version; no committed file holds it. `make ver-*` tags the current pushed
commit and pushes only the tag, so a release has no commit or test run of its own. The publish
workflow looks up the Test run of that exact commit on the default branch, waits for it if needed, and
publishes only if it passed. After a failed or cancelled run, rerun Test, then the failed publish job.
Any other commit builds as `<last release>+g<hash>`, which PyPI refuses.
