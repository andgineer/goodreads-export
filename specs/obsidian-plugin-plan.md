# Obsidian plugin that installs and drives goodreads-export (#35)

Once built, lasting decisions go to `specs/obsidian-plugin.md` and this plan is deleted.

## Decision to confirm: where the plugin is published
- Obsidian's directory forbids plugins that "install or update themselves or their dependencies". Automatic install therefore rules out a directory listing.
- **Automatic install, published on our GitHub (recommended, as you asked):** the user adds it through BRAT (a plugin for installing unlisted plugins) or by copying files. No terminal, but it can't be found in Obsidian's search.
- **Directory listing, manual install:** it can be found in search, but the user must paste install commands into a terminal.
- Recommended because removing the terminal is the point. Keep the installer separate so a listed edition can omit it later.

## What the user gets
- Obsidian runs no plugin code until a plugin is enabled, so installation starts on first enable, with progress and a Retry button.
- If a weekly job already exists, there is nothing to set up: the plugin shows its folder, day and time, already filled in.
- Otherwise they choose a books folder, day and time, and press "Set up". Sign-in opens in a browser window if needed.
- Commands: Import now, Sign in, Show status. A status bar item shows up to date, pending, or needs attention.
- Desktop only. Phones read the synced notes. No delete or prune button in the first version.

## Steps
1. **Fix #39 first** in `templates/default/regex.toml`: start at the first ISBN line and end at the last generated Calibre link. Test paragraphs, quotes, lists, embedded links and repeat imports. Mention in the docs that customized templates need the same change.
2. **Add `status --json`** to the CLI: state, message, last success, next due, folder, schedule, template choice, the program the job runs, version. Keep the existing text and exit codes. Distinguish "sign-in required" and "not configured". Release it.
3. **Prove the risky part:** from a bare plugin, install and run `status` on macOS, Windows and Linux. Stop and revisit if security tools or sandboxed Obsidian (Flatpak, Snap) block it.
4. **Create a separate repository**, `goodreads-export-obsidian` (TypeScript). Here, `v*` tags publish to PyPI; plugin releases need their own versions.
5. **Installer:** reuse a compatible existing program, otherwise download a pinned `uv`, verify its SHA-256, and install a pinned goodreads-export. `uv` supplies Python.
   - Look for an existing program on PATH, in the usual install locations, and in the weekly job. Obsidian started from the desktop may not see the terminal's PATH.
   - If the existing program is too old, install the plugin's copy beside it and ask before switching an existing job to that copy.
   - Keep everything in the per-user app data folder, never in the vault, which may be synced. No admin rights or PATH changes.
   - Install to a temporary folder and switch only on success. A plugin update may upgrade its own copy, never the user's.
6. **Runner:** call the program by absolute path with an argument list, no shell. One operation at a time; show the program's own error text.
7. **Interface:** wire settings to `schedule set` (which also gets Chromium and runs the first import), buttons to `sync` and `login`, and status to `status --json` on startup and after each run.
   - There is one schedule per computer user. Read it before showing any setup form.
   - Job exists: adopt it as is. Fill in its folder, day and time from `status --json`, and do not call `schedule set` or ask for the folder.
   - Its folder is outside the open vault: still adopt it, say that the books are not in this vault, and offer "Use a folder in this vault". Compare resolved paths, because the vault may be opened through a symlink.
   - Changing the folder replaces the job, so confirm first, naming the old and new folders.
   - Call `schedule set` on an adopted job only when the user edits the settings. It replaces the whole job, so pass back the existing template choice and run it with the program the job already uses.
8. **Removal:** disabling the plugin leaves the weekly job running, and the settings say so. A "Remove what the plugin installed" button deletes only the job the plugin created and its own copy of the program, never books.
   - A job or program the user set up is left alone, and the plugin says so. Changing that job's day or time from the plugin does not make it the plugin's.
   - Record that the plugin created the job in the per-user app data folder, not in the vault: a synced vault would carry the record to another computer. Without a record, treat the job as the user's.
   - If the job runs the plugin's own copy, never delete that copy while keeping the job.
9. **Docs:** English and Russian install pages here. The plugin README discloses downloads, network use, the Goodreads account and files outside the vault.

## When things go wrong
- **Obsidian closed or reloaded during an operation:** on macOS and Linux a running import, sign-in or setup finishes by itself. On Windows it stops and can be started again. After a reload the plugin is usable at once, not locked by its own earlier page.
- **The job's program is missing or damaged:** needs attention, never "up to date", even if a manual import through another copy works. Offer to switch the job, with confirmation.
- **The books folder is gone:** a folder the user enters is created. A kept folder is not, because its disk may be unmounted.
- **Install interrupted or offline:** the previous copy keeps working, and Retry starts cleanly.
- **Setup interrupted before the job is recorded as the plugin's:** the job counts as the user's.
- **Two windows or vaults:** one operation at a time; the other says so and recovers by itself.
- **Commands shown to the user** work when pasted into that system's default terminal, including paths with spaces.

## When review is finished
- CI must pass on all three systems, with the real pinned install, before each review.
- Repeat the review only after fixing a problem that loses data, breaks an import, installation or setup, or leaves the user stuck.
- Fix smaller problems, such as wording, without another round.

## Checks
- CLI: `pytest` and `pre-commit run --all-files`.
- Plugin: unit tests for checksum failure, offline, interrupted install, existing program, adopting an existing job without asking for its folder, a job folder outside the vault, editing a job with custom templates, removal with a user-created job and paths with spaces; CI installs on all three systems.
- By hand: clean machine to first import, expired sign-in, weekly run with Obsidian closed, removal.

## Not included
Phone import, the title link bug (#38), and a directory listing.
