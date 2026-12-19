# Scheduled Goodreads import

[Issue #25](https://github.com/andgineer/goodreads-export/issues/25) automates the existing
CSV-to-Markdown workflow. One command installs a per-user job that downloads a fresh Goodreads
export and applies it to the configured books folder. The default is **every Friday**. Desktop
notifications tell the user when to sign in. A separate check in `../linux-conf` handles email.

## Commands

| Command | Proposed behavior |
| --- | --- |
| `goodreads-export schedule set ./books` | Resolve and save the absolute books folder, check login, install the weekly job, and run the first import so the user can verify setup immediately. |
| `goodreads-export schedule set ./books --weekday Tue --time 18:30` | Update the target or weekly schedule in place. Use the machine’s local time. Reuse the account profile. |
| `goodreads-export schedule get` | Show the configured target, weekday and time. |
| `goodreads-export schedule delete` | Unregister the job and remove its runner. Keep the books and reusable login profile. |
| `goodreads-export sync` | Run the same download and import as the scheduled job, using the saved target and template settings. |
| `goodreads-export login` | Open the job’s browser profile for interactive sign-in. Once authenticated, run the pending import immediately. |
| `goodreads-export status` | Print a short health report and return an exit code suitable for a monitor. |

## 1. Port the scheduler from news-recap

Copy the platform installation, removal, runner templates, logging and relevant tests from
[`automation.py`](../../news-recap/src/news_recap/automation.py),
[`scripts/`](../../news-recap/src/news_recap/scripts/) and
[`test_automation.py`](../../news-recap/tests/test_automation.py). Use Goodreads-specific job
names and invoke `goodreads-export sync`. Carry over executable resolution, including
`--venv`, so the scheduled job uses the same installation as interactive setup.

| Platform | Adaptation for a weekly import |
| --- | --- |
| macOS | Install a user LaunchAgent with a weekday, hour and minute in `StartCalendarInterval`. |
| Linux | Install a systemd user oneshot service and a weekly timer with `Persistent=true`. |
| Windows | Register a weekly Task Scheduler trigger for the selected weekday under the installing user, with `StartWhenAvailable` enabled. |

Use Friday at **03:00 local time** by default, keeping the existing news-recap execution time.
This controls when the import runs. Alerts follow failures as they are detected. Store paths as
absolute paths and pass them safely when they contain spaces. Accept the existing import
options `--config` and `--builtin-name` during setup and save the chosen template settings.
After sleep or a missed run,
catch up once for the latest due occurrence when the user job can run. On macOS, also check for
a missed occurrence when the agent loads after login. Reinstalling must leave one registered job.

## 2. Download and apply the export

1. During `schedule set`, verify Playwright and its Chromium browser are available. Use a
   dedicated persistent profile in the current user’s application data directory, outside the
   books folder. If Goodreads requires authentication, open that profile visibly and ask the
   user to sign in on Goodreads. Verify access to the export page before reporting setup ready.
2. In the scheduled worker, open the same profile headlessly at the
   [Goodreads export page](https://www.goodreads.com/review/import). Record any previous export,
   click **Export Library**, and wait for the new export to finish. Goodreads can reuse the
   download URL. Check the generation transition and available creation time before accepting
   the file. Bound the wait and report a failure if freshness cannot be established.
3. Download into a temporary file and validate it with the existing
   [CSV parser](../src/goodreads_export/goodreads_book.py). Apply it through the same
   [import path](../src/goodreads_export/main.py) as `import BOOKS_FOLDER -i FILE`, including
   target-specific templates and any explicitly configured template selection. Record success
   only after the Markdown import finishes. Clean up the temporary export.
4. Serialize login, manual sync and scheduled sync so two processes cannot use the same profile
   or write the library concurrently. A failed download must leave the previous successful
   import available. Retrying an interrupted run should converge through the existing importer.

## 3. Persist health and report it locally

Record the active schedule, last attempt, last successful import and any unresolved failure in
per-user storage. Write status updates atomically. Tie the success timestamp to the configured
target so changing the folder cannot make a new target appear up to date.

`status` works offline and only reads local state. Include the last success and, for a problem,
its cause and the next action. Use the configured local schedule to find the most recent due
occurrence. Allow the worker’s bounded run window to finish before declaring it overdue.

| Condition | Exit | Expected report |
| --- | --- | --- |
| Last due import completed, or a new schedule is still within its first run window | 0 | Up to date, or first import pending |
| Goodreads explicitly requests authentication | 1 | Login required. Run `goodreads-export login`. |
| Download, validation or import failed | 1 | Failed step and actionable error. Run `goodreads-export sync` to retry. |
| A due import has no success after its run window | 1 | Overdue, with the expected run and last success |
| Schedule missing or state unreadable | 1 | Explain what is missing and how to check or reinstall the schedule |

On confirmed login expiry, persist the problem and send one native desktop notification with the
recovery command through macOS Notification Center, Windows notifications or the Linux desktop
notification service. If desktop delivery is unavailable, retain the pending alert for a later run.
Keep the failure visible to `status` across restarts and notification dismissal. Timeouts and
site outages produce their own error. Successful authentication triggers a catch-up import, and
its outcome determines the new health state.

## 4. Add the linux-conf email check

Add `../linux-conf/osx/goodreads_status_check.sh`, following
[`dinary_backup_check.sh`](../../linux-conf/osx/dinary_backup_check.sh). Source
[`common.sh`](../../linux-conf/osx/common.sh), resolve the CLI in cron’s environment, and use
`step` to run `goodreads-export status`. Append the result to the shared sync log. For any
nonzero exit, including a missing executable, send the captured diagnostic with
`send_fail_email` and return a failure. A healthy check exits silently apart from the log.

Deploy the script through [`copy_scripts.sh`](../../linux-conf/osx/copy_scripts.sh) and add
it to the existing [monitoring crontab](../../linux-conf/osx/crontab) as a daily check.
The weekly native job owns the import. The daily script only checks health, so it can detect
a missed Friday run even when the importer itself never started.

## Verification

- Port scheduler tests for all three platforms. Check Friday defaults, weekday/time overrides,
  paths with spaces, reinstall, removal and one catch-up after a missed occurrence.
- Exercise first login, profile reuse, an existing export link, generation timeout, malformed
  CSV, failed import and overlapping runs. Use synthetic CSV fixtures. Import the same valid
  export twice and check that the second run adds no duplicates.
- Test `status` with a fixed clock before and after the weekly deadline, on login expiry,
  after restart and after recovery. Verify an expired session generates one desktop alert
  and an unavailable notification service still leaves a useful CLI diagnostic.
- Test the linux-conf wrapper with stubbed status and mail commands. Verify healthy, expired,
  overdue and missing-CLI outcomes. Smoke-test installation, a scheduled run, desktop
  notification and removal under a real user session on each supported OS.
