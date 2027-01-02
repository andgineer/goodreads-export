# Obsidian plugin

A desktop plugin that installs goodreads-export and sets up its weekly import, so that an Obsidian
user never needs a terminal. It lives in
[its own repository](https://github.com/andgineer/goodreads-export-obsidian), because version tags
here publish the Python package and plugin releases need their own versions. See
[issue #35](https://github.com/andgineer/goodreads-export/issues/35).

The plugin contains no import logic. It relies only on the command line and the
[machine-readable status](scheduled-goodreads-import.md#health).

## Publication

- It is distributed from our GitHub, mainly through BRAT. Obsidian's directory forbids plugins that
  install their dependencies, and removing the terminal is the point of this one.
- The installer is separate from the rest, so that an edition for the directory could omit it.
- Desktop only. Phones read the synced notes.

## Installing the program

- Installation starts when the plugin is first enabled and can be retried.
- A compatible program that already exists is reused: first the one the weekly job runs, then one the
  user installed, then the plugin's own copy. The minimum version is the first one that
  reports its status in machine-readable form.
- Otherwise the plugin installs a fixed release of goodreads-export with a fixed release of uv, whose
  checksum is verified before it runs. uv supplies Python. Nothing in a vault can change what is
  installed.
- The plugin's copy lives in the per-user application data folder, never in the vault, which may be
  synced to other computers. No administrator rights and no changes to PATH.
- A new copy is completed and checked on the side before it replaces the previous one, so a failure
  leaves a working program. The path that the weekly job uses does not change with upgrades.
- The plugin upgrades only its own copy, never the user's program.
- A sandboxed Obsidian (Flatpak, confined Snap) is refused with an explanation: it can reach neither
  the scheduler nor the real application data, and would report that no job exists.

## The weekly job

There is one job per computer user, whichever vault is open.

- An existing job is adopted as it is. The plugin never asks for settings it can read, and never sets the
  schedule again unless the user edits it.
- A job whose folder is outside the open vault is adopted too. The plugin says so and offers a folder
  in this vault. Real paths are compared, because a vault may be opened through a symlink.
- Changing the folder replaces the job, so the user confirms it, seeing both folders. Replacing a job
  whose settings are unreadable also needs confirmation.
- A missing books folder is created only when the user enters it. A folder kept from the existing job is
  not, because its disk may be unmounted.
- An edit keeps the template choice and the program of the job. If that program is missing or too old,
  the user is asked before the job is switched to another one.
- If the job changes while the user is confirming, nothing is done.
- All open vaults share one lock, so only one of them changes anything at a time.
- Closing or reloading Obsidian must not make a running import fail or block later operations. Windows
  stops an import started from Obsidian together with it; the weekly job is not affected.

## Ownership and removal

- A job belongs to the plugin only if the plugin created it where there was none. Editing, moving or
  switching the user's job does not make it the plugin's.
- This is recorded in the per-user application data folder, never in the vault, where sync would
  carry it to another computer. The record describes the exact job. Without a matching record, the
  job is the user's.
- Disabling the plugin leaves the job running. A separate button deletes the plugin's own job and its
  own copy of the program. Books, the browser profile and everything the user set up stay.
- The plugin's copy is never deleted while a remaining job runs it, or may run it.
- After removal, the program is installed again only when the user asks.

## Showing health

- The status bar tells up to date, pending, not set up or needs attention. Errors are shown in the words of the
  program, except that its commands are replaced by the matching actions of the plugin: the plugin's
  copy is not on PATH.
- A terminal command shown to the user must work when pasted into the default terminal of that system,
  whatever characters its path contains.
- A weekly job whose program is missing or damaged needs attention, even if its last import succeeded.
- Signing in is offered for a failed import as well as for an expired session, because Goodreads may
  refuse a session without saying that it has expired.
- There is no command to delete or prune books.
