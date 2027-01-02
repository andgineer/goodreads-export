# Obsidian plugin

Your Goodreads library in Obsidian, updated every week. No terminal.

## Install

1. [Open BRAT in Obsidian](obsidian://show-plugin?id=obsidian42-brat), install and enable it. BRAT
   installs plugins from GitHub.
2. [Add Goodreads Export](obsidian://brat?plugin=andgineer/goodreads-export-obsidian): choose
   **Latest version** and press **Add plugin**.
3. Open **Settings → Goodreads Export**, press **Set up** and sign in to Goodreads.

Your first import starts right away and takes a few minutes. After that, new books and reviews arrive
every week, even when Obsidian is closed.

??? note "The links don't open Obsidian?"
    In Obsidian, open **Settings → Community plugins → Browse**, install and enable **BRAT**. In its
    settings, press **Add beta plugin** and paste `andgineer/goodreads-export-obsidian`.

## Good to know

- **Something is wrong?** The status bar says **needs attention**. Open the plugin settings and press
  **Sign in** or **Import now**. Do the same if a desktop notification asks you to run
  `goodreads-export login`.
- **Already have a weekly import?** The plugin finds it. There is nothing to set up.
- **Removing it:** first press **Remove what the plugin installed** in the plugin settings, because
  disabling the plugin leaves the weekly import running. Your books always stay.
- **Desktop only:** macOS, Windows, and Linux with systemd. Obsidian from Flatpak or a confined Snap does
  not work; use the package from [obsidian.md](https://obsidian.md/download).

[What it downloads, privacy and other details](https://github.com/andgineer/goodreads-export-obsidian/blob/main/DETAILS.md)
