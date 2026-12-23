# Back up and recover app data

Go to Settings › Printers & connection › **Printer firmware & app recovery** and press **Download full app backup**. You get a ZIP with
Deja Vu1's own data. It isn't a backup of the printer's firmware or its configuration.

## What's in it

The ZIP has the files from the app's data folder: your library and original files, their index and thumbnails, the list of printers,
queues, automations, the maintenance log of each printer, head and spool records, measured recipes, working presets, settings and saved
time-lapse frames.

It leaves out half-finished restores and updates, links to other folders and temporary files. Slicing engines you installed, presets you
exported to another place, names and preferences that only live in your browser, and files on the printer aren't part of it either.

API keys, notification tokens and passwords in addresses are taken out of the settings, and a list in the ZIP (the manifest) says which
ones. Your files and camera pictures are kept exactly as they are, so store the ZIP somewhere private. The checksums in it can tell you
that a file is damaged, but they can't tell you whether to trust whoever made it.

The backup stops if data changes while it's being made, if a file is over 64 MB, or if there are more than 10,000 files, more than 512 MB
unpacked or a ZIP over 256 MB. Finish what's still being copied or recorded and try again. If you have more data than that, stop the app
and copy the whole data folder yourself. It never leaves something out without saying so.

## Restore without replacing existing data

1. Choose **Preview a backup** and pick the ZIP. It has to be a full app-data backup (version 2), because older exports only had some of
   the settings.
2. Look at which files differ and which keys were left out. Before anything is written, the app checks the manifest, the paths,
   duplicates, sizes, JSON and the checksum of every file.
3. Confirm **Create a separate restored copy**. It makes a new folder, which only appears once it's complete. If the disk is full or a
   write fails, only that unfinished folder is removed. Your current data and the ZIP stay as they were, and so they do if you throw a
   preview away.
4. Stop the running app and open the recovery folder it shows you. Double-click **Start restored app.command** on Linux or a Mac, or
   **Start restored app.bat** on Windows. That starts the app you already have with the restored data, so don't delete the app itself.
5. Enter your keys again, check the printer addresses and the nozzles you have fitted, and then check the slicing engine. A restored copy
   starts with automations, the queue moving on by itself, Auto-print, notifications and outside connections switched off. Your queue and
   records are still there when you switch them back on.

To go back to your earlier data, stop the restored copy and use your normal launcher. Working presets keep working because their paths are
rewritten, but on another computer you may have to pick the engine and exported presets again. A slice or a camera recording that was
still running when you made the backup doesn't continue.

I tested the preview, the restore, recovery after a failure and the launcher it makes on Linux. The Windows and Mac launchers are made the
same way, but they haven't been run yet.
