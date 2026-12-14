# Deja Vu1 for OrcaSlicer

A plugin for OrcaSlicer 2.5 and newer that puts your Snapmaker U1, as Deja Vu1 sees it, beside the plate.

- **Deja Vu1 panel:** a panel docked beside the 3D view lists every printer Deja Vu1 knows, its state, progress, time
  left and what each head holds (colour and material, the head on the toolhead marked). It asks Deja Vu1 again every
  five seconds while it is open, and has an Ask again button.
- **Check with Deja Vu1:** after each export, the G-code is copied into Deja Vu1's Files and Confirm Print's verdict
  comes back in a message: what would block the print, what to read first, the time and filament. The exported file is
  never changed and the export always finishes, even when Deja Vu1 is not running. The print itself still starts in
  Deja Vu1, through Confirm Print.

The plugin talks only to the Deja Vu1 address in its settings (`http://localhost:8000`, this computer, by default) and
goes through Deja Vu1's usual checks. When Deja Vu1 lets only paired devices in, run the plugin on the computer Deja
Vu1 runs on.

## Install

1. Close OrcaSlicer.
2. Copy the `deja-vu1` folder (the one holding `deja_vu1.py`) into OrcaSlicer's data folder, under `orca_plugins` (Help, Show Configuration Folder opens the data folder):
   - Windows: `%APPDATA%\OrcaSlicer\orca_plugins\deja-vu1\`
   - macOS: `~/Library/Application Support/OrcaSlicer/orca_plugins/deja-vu1/`
   - Linux: `~/.config/OrcaSlicer/orca_plugins/deja-vu1/`
3. Start OrcaSlicer and accept the question about reaching `http://localhost:8000`.
4. Open the panel from the Plugins dialog (Deja Vu1 panel, Run). To check each export, choose "Check with Deja Vu1"
   where your process settings list post-processing plugins.

Settings live in the plugin's Config tab: `address` (where Deja Vu1 runs), `after_export` (`check` or `off`) and
`refresh_seconds` (2 to 120).

## What has been checked

`tests/test_orca_plugin.py` in the Deja Vu1 repository loads the plugin with a stand-in for OrcaSlicer's `orca` module,
written from OrcaSlicer's plugin developer pages (read 14 December 2026), and runs its requests against a real Deja Vu1
server. It has not run inside a real OrcaSlicer yet. Snapmaker Orca has no plugin system in its release notes up to
V2.4.2; for it, and for any slicer without plugins, use the hand-off script in `../slicer-handoff/`.

## Licence

This folder alone is licensed under the GNU Affero General Public License version 3 (AGPL-3.0, `LICENSE`), the licence of
OrcaSlicer itself, because the plugin runs inside OrcaSlicer's own Python interpreter. The rest of Deja Vu1 stays under
the MIT licence in the repository's root. The plugin shares no code with Deja Vu1: it only sends requests to it.
