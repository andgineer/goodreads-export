# Scheduled Goodreads import

One command installs a per-user job that downloads a fresh Goodreads export every week and applies
it to the configured books folder. See [issue #25](https://github.com/andgineer/goodreads-export/issues/25).

## Schedule

- The default is **every Friday at 03:00** local time. The user can choose another weekday and time.
- The job is registered with the platform's own scheduler: launchd on macOS, a systemd user timer on
  Linux, Task Scheduler on Windows. There is no background process of our own.
- One schedule, one books folder. Setting it again replaces the previous job. If installation fails,
  the previous job is restored.
- A missed run, for example while the computer slept, is made up once for the latest due time.
- Setup runs the first import immediately, so the user sees at once whether it works.
- The job uses the same installation and template choice as the interactive setup.
- Removing the schedule keeps the books and the browser profile.

## Sign-in

- Users can prepare Chromium separately without signing in or scheduling anything. The offline
  machine-readable report checks for the matching browser executable. A caller can forbid downloads
  even if the browser disappears between the check and an import.
- The job has its own browser profile, stored in the user's application data and never inside the
  books folder, which may be synced or shared.
- The user signs in on the Goodreads site in a visible browser window. The program never asks for or
  stores the password.
- Scheduled runs are headless and never open a window. When sign-in expires, the user gets one
  desktop notification that tells them how to sign in, from the Obsidian plugin or a terminal. If it
  cannot be delivered, a later run tries again.
- Signing in again also runs the import.

## Getting a fresh export

Goodreads can reuse the download address and show the link before the file is ready. An export is
accepted only when the page was seen generating it, it is newer than the previous one, and the file
is actually being served. If freshness cannot be established within a bounded time, the run fails:
a reported failure is better than silently importing last week's data.

Goodreads normally takes most of a minute to prepare the file, so a run waits up to 5 minutes for it
and never requests it again. A scheduled run retries only when the export page itself does not open,
after 1 minute and again after 5 more. Nothing has been requested at that point, so a retry cannot
discard an export in progress. Manual commands report the problem immediately. The reported failure
names the step that timed out.

The export is downloaded to a temporary location, validated, applied through the same import as a
manual CSV, and removed.

## Running safely

- Sign-in, manual sync and scheduled sync never overlap. A scheduled run waits up to 15 minutes for
  another run to finish, while a manual command reports the conflict immediately.
- A failed download leaves the library untouched. Repeating an interrupted run is safe.
- Scheduled imports never delete book notes, see [library.md](library.md#books-removed-from-goodreads).

## Health

The outcome of each run is recorded locally. The status command only reads this record, works offline
and never starts an import, so an external monitor can call it as often as it likes. Because it
compares the last success with the schedule, it also detects a job that never started.

| Condition | Exit code | Report |
| --- | --- | --- |
| Last due import completed, or still within the 25 minutes allowed for a run | 0 | Up to date, or pending |
| Goodreads requires sign-in | 1 | The command to sign in |
| Download, validation or import failed | 1 | The failed step and how to retry |
| No success after the allowed time | 1 | Overdue, with the expected time and last success |
| Schedule missing or record unreadable | 1 | What is wrong and how to fix it |

The same report is available in a machine-readable form, so that another program can show the health
and take over an existing job without asking the user again.

- It is always one complete answer, also when the schedule is missing or its record is unreadable.
  Each condition above is a separate state, and a missing schedule differs from an unreadable record.
  Anything unknown is reported as unknown. Exit codes are the same as for the text report.
- It contains everything needed to set the same schedule again: the folder, day, time and explicit
  template choice.
- It names the program the job really runs, read from the installed job itself. Several copies of the
  program can exist on one computer, and the one answering may not be the one the job uses. This is
  reported even if the schedule record is missing or unreadable.
- It includes the version of the answering program, so the caller can decide on compatibility.

Alerting beyond the desktop notification, such as email, is left to external monitoring built on the
exit code.
