# Obsidian plugin

Your Goodreads library, searchable and interconnected in Obsidian.

## Install

1. [Open BRAT in Obsidian](obsidian://show-plugin?id=obsidian42-brat), install and enable it.
2. [Add Goodreads Export](obsidian://brat?plugin=andgineer/goodreads-export-obsidian), choose
   **Latest version** and press **Add plugin**.
3. Follow the instructions shown on first use or in **Settings → Goodreads Export**.
   If needed, copy the commands into a terminal to install the importer and Chromium.
   Return to the plugin, choose a folder and press **Set up** to sign in to Goodreads.

??? note "The links don't open Obsidian?"
    In Obsidian, open **Settings → Community plugins → Browse**, install and enable **BRAT**. In its
    settings, press **Add beta plugin** and paste `andgineer/goodreads-export-obsidian`.

## Good to know

- **Something is wrong?** The status bar says **needs attention**. Open the plugin settings and press
  **Sign in** or **Import now**. A desktop notification tells you when Goodreads needs you to sign in
  again.
- **Already have a weekly import?** The plugin finds it. There is nothing to set up.
- **Removing it:** first press **Remove what the plugin installed** in the plugin settings, because
  disabling the plugin leaves the weekly import running. Your books always stay.
- **Desktop only:** macOS, Windows, and Linux with systemd. Obsidian from Flatpak or a confined Snap does
  not work; use the package from [obsidian.md](https://obsidian.md/download).
