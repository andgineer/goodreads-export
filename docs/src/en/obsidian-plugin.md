# Obsidian plugin

The [Goodreads Export plugin](https://github.com/andgineer/goodreads-export-obsidian) installs the
import program and sets up the weekly import, so you don't need a terminal. It works in Obsidian on
macOS, Windows and Linux. On a phone, read the notes that your vault sync brings there.

## Install

The plugin is not in Obsidian's own plugin directory, because the directory does not accept plugins
that install a program. Add it with BRAT, a plugin that installs other plugins from GitHub:

1. In Obsidian, open **Settings → Community plugins**. Find, install and enable **BRAT**.
2. In the BRAT settings, choose **Add beta plugin** and enter `andgineer/goodreads-export-obsidian`.
3. Enable **Goodreads Export**. It downloads the import program in the background.
   If this fails, open its settings and press **Retry**.

??? note "Install without BRAT"
    Download `main.js`, `manifest.json` and `styles.css` from the
    [latest release](https://github.com/andgineer/goodreads-export-obsidian/releases/latest).
    Put them into the `.obsidian/plugins/goodreads-export/` folder of your vault, restart Obsidian
    and enable the plugin.

## Set up the weekly import

Open **Settings → Goodreads Export**.

If you already have a weekly import, there is nothing to set up. The plugin shows its folder, day
and time. If your books are outside the open vault, it says so and offers a folder in this vault.

Otherwise, choose a books folder, a day and a time, and press **Set up**. Sign in to Goodreads in
the browser window that opens. The first import starts immediately and takes a few minutes.

There is one weekly import per computer user. Before the plugin moves it to another folder, it shows
both folders and asks you to confirm. The notes in the old folder stay there.

## Use it

The import runs every week, even when Obsidian is closed. The status bar shows whether your library
is up to date, pending or needs attention.

| Command | What it does |
| --- | --- |
| **Import now** | Import immediately. |
| **Sign in** | Sign in to Goodreads again and import. Use it if an import fails. |
| **Show status** | Show the last and next import and any problem. |

If a desktop notification asks you to run `goodreads-export login`, use **Sign in** instead.

## Remove it

Disabling the plugin leaves the weekly import running. To stop it, first press
**Remove what the plugin installed** in the plugin settings, then disable the plugin.

The button removes the weekly import only if the plugin set it up, and removes the plugin's own copy of the
program. It never removes your books, or an import or a program that you set up yourself. To remove
your own import, run `goodreads-export schedule delete`.

## Limitations

- Obsidian installed from Flatpak, or from a confined Snap, can't reach the system scheduler.
  Use a package from [obsidian.md](https://obsidian.md/download).
- On Linux, the weekly import requires systemd.
- On Windows, closing Obsidian stops an import started from it. Weekly runs are not affected.

The plugin's [README](https://github.com/andgineer/goodreads-export-obsidian#readme) lists everything
it downloads and the folders it uses.
