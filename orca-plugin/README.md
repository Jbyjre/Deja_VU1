# Deja Vu1 for OrcaSlicer

This is a plugin for OrcaSlicer 2.5 and newer that puts your Snapmaker U1 next to the plate, the way Deja Vu1 sees it.

- **The Deja Vu1 panel** sits beside the 3D view and lists every printer Deja Vu1 knows, with its state, progress, time left and what each head holds (colour, material, and which head is on the toolhead). It asks again every five seconds while it's open, and there's an Ask again button.
- **Check with Deja Vu1** copies each exported G-code file into Deja Vu1's Files and shows you Confirm Print's verdict in a message: what would block the print, what to read first, the time and the filament. Your exported file is never changed, and the export finishes even if Deja Vu1 isn't running. You still start the print in Deja Vu1, through Confirm Print.

The plugin only talks to the Deja Vu1 address in its settings (`http://localhost:8000`, this computer, unless you change it) and goes through Deja Vu1's usual checks. If you only let paired devices in, run the plugin on the computer that runs Deja Vu1.

## Install

1. Close OrcaSlicer.
2. Copy the `deja-vu1` folder (the one with `deja_vu1.py` in it) into OrcaSlicer's data folder, under `orca_plugins`. Help, Show Configuration Folder opens the data folder:
   - Windows: `%APPDATA%\OrcaSlicer\orca_plugins\deja-vu1\`
   - macOS: `~/Library/Application Support/OrcaSlicer/orca_plugins/deja-vu1/`
   - Linux: `~/.config/OrcaSlicer/orca_plugins/deja-vu1/`
3. Start OrcaSlicer and say yes when it asks about reaching `http://localhost:8000`.
4. Open the panel from the Plugins dialog (Deja Vu1 panel, Run). To check each export, choose "Check with Deja Vu1" where your process settings list post-processing plugins.

The plugin's Config tab has its settings: `address` (where Deja Vu1 runs), `after_export` (`check` or `off`) and `refresh_seconds` (2 to 120).

## What has been checked

I haven't run it inside a real OrcaSlicer yet. `tests/test_orca_plugin.py` in the Deja Vu1 repository loads it with a stand-in for OrcaSlicer's `orca` module, written from OrcaSlicer's plugin developer pages (read 14 December 2026), and runs its requests against a real Deja Vu1 server.

Snapmaker Orca's release notes up to V2.4.2 don't mention a plugin system. For that one, and any slicer without plugins, use the hand-off script in `../slicer-handoff/`.

## Licence

This folder alone is under the GNU Affero General Public License version 3 (AGPL-3.0, `LICENSE`), which is OrcaSlicer's own licence, because the plugin runs inside OrcaSlicer's Python interpreter. The rest of Deja Vu1 is under the MIT licence in the repository's root. The plugin shares no code with Deja Vu1 and only sends requests to it.
