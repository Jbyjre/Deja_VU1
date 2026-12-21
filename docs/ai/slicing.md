# Slicing and the slicing engine

Read this when: a person wants to slice a model, install or find the slicing engine, understand which engine builds were tested, or fix a failed slice.

## What slices

Deja Vu1 does not slice by itself. It writes a profile, runs Snapmaker Orca (or OrcaSlicer) as a separate program at lower priority, and reads the G-code back. Snapmaker Orca is AGPL-3.0; Deja Vu1 does not bundle it, copy its code, or rewrite G-code to fake layer heights. Everything else in the app works without an engine: connecting printers, watching, Confirm Print, files, the queue, the twin. G-code sliced elsewhere can be uploaded and checked by Confirm Print.

The Slicer screen is part of the dashboard. Making G-code needs the engine.

## Get an engine

In the Slicer, the **Engine** card:

- **Install engine** downloads Snapmaker's own release into `backend/data/engine/`. It is kept apart from any copy the person already has: Deja Vu1 runs its copy with its own data folder, so the person's own Snapmaker Orca is never read or changed.
- **Use my own Snapmaker Orca** points at a copy the person installed. Deja Vu1 looks in the usual install folders, one level deep, for names containing "orca", runs nothing while looking, and uses a copy it finds as "detected" before it offers a download. `DEJAVU_SLICER_PATH` names the program for one start.
- **Update** installs a newer release. The card also sets a time limit per slice.

If Snapmaker Orca or OrcaSlicer is already on the computer, nothing needs installing.

### What the installer downloads

The newest stable release of `Snapmaker/OrcaSlicer` for this computer, chosen by file name:

| System | File | Note |
|---|---|---|
| Linux | `Snapmaker_Orca_Linux_AppImage_Ubuntu2404_V<version>.AppImage` | 64-bit Intel and AMD only. Snapmaker publishes no ARM build, so a Raspberry Pi cannot use the managed engine. |
| Windows | `Snapmaker_Orca_Windows_V<version>_portable.zip` | About 175 MB; about 4 minutes on the real run. |
| macOS | `Snapmaker_Orca_Mac_universal_V<version>.dmg` | No real macOS run is recorded. |

Only https, and only github.com and the `githubusercontent.com` hosts its downloads redirect to. Size is checked. The v2.4.1 files are pinned by SHA-256 (hashed on 21 November 2026) in `backend/engine_installer.py`; a newer release is checked against the digest GitHub lists. With neither, the file is refused unless the person presses **Install anyway**, and it is recorded as unverified. Tell the person plainly what **Install anyway** skips.

The install downloads to a working folder, unpacks to a staging folder, starts the engine once to read its version, and only then moves it into place. A failed or cancelled install leaves the engine that worked. On Linux the AppImage is unpacked with its own `--appimage-extract`, which needs no FUSE.

On Linux the engine needed `libwebkit2gtk-4.1-0` and `libegl1` before it would start; the app's missing-library advice names them.

## Which builds were run

Record in `docs/engine-support.md`; `backend/engine_support.py` holds it in code and a test keeps the two equal.

| Engine | Version | System | Shared layer heights | Per-head layer heights |
|---|---|---|---|---|
| Snapmaker_Orca | 02.08.01.55 | Linux | Tested | Tested |
| Snapmaker_Orca | 01.10.01.50 (the v2.4.1 release the Slicer installs) | Linux | Tested | Not available in this build |
| Snapmaker_Orca | 01.10.01.50 (v2.4.1; reads as 2.4.1 on Windows) | Windows | Tested | Not available in this build |
| OrcaSlicer | 2.4.2 | Linux | Tested | Not available in this build |

Any other build still slices. The engine card shows "Tested" for a recorded build and "Ready to slice" otherwise. An untested build never blocks a slice. A profile with different heights per head is refused unless the engine's own exported options show it supports them; there is no fallback to one shared height.

v2.4.1 names itself two ways: `--help` prints `Snapmaker_Orca-01.10.01.50` and its exported settings say `"version": "2.4.1"`. A Windows build prints `--help` to its own console window, so Deja Vu1 reads the version from the exported settings file there.

## What ran for real

- Windows 11, 22 November 2026: the Install engine button installed v2.4.1 in 4 minutes 3 seconds; it sliced the 3DBenchy in 12.7 seconds, a 20 mm cube (100 layers, 9 minutes, 3.9 g) and two 16 mm cubes (80 layers, 33 minutes, 11.6 g). The two-cube plate printed to the end on a real U1. An unreadable file and a model bigger than the U1 were refused in words.
- Linux, 22 November 2026: `python3 tools/engine-selftest.py` ran 9 of 9 steps, including a 3DBenchy slice in 6.4 seconds (240 layers, 0.53 h, 12.08 g).
- Not run: the macOS install, the installer's own download and unpack on Linux, and a painted, cut or several-plate project on the real engine.
- The engine's own arrange and orient crash on Windows (exit code 3221225477). Deja Vu1 does not use them: it arranges and orients itself and slices plate projects with `--arrange 0 --orient 0`. The cause of the crash is not known.

## Files it takes

STL, 3MF, OBJ and STEP. STEP needs the engine (the app asks it to export STLs). Projects from Snapmaker Orca, OrcaSlicer, Bambu Studio, PrusaSlicer and other slicers on the computer open after the person says yes, converted to the U1 as they open. A 3MF reaches the engine as a temporary copy; the library file is never changed. If the engine refuses a 3MF as too new (code -24), Deja Vu1 retries once with `--allow-newer-file`.

The sample 3DBenchy (CC0) comes with **Add sample files**.

## Reading a failed slice

- The slice bar shows a cause with **Why?**. When the engine finds no model inside the plate (codes -50, -51 or -52) the message says which object reaches past which edge and by how much, or how tall it is against the printer's limit.
- A model bigger than the U1's 270 mm build volume is refused with a **Scale to fit** button.
- A slice waits for a fresh engine check when the engine program was updated, replaced or swapped since the last check. Deja Vu1 never slices with a program whose version it has not read since the file changed.
- Jobs belong to one printer, can be cancelled, and at most eight are active or waiting. A job that was running when the app stopped shows as failed and interrupted at the next start.
- The Slicer can export one help report for a failed slice (`POST /api/slicer/report`), with home folders shown as `~`.

## Other slicers

A post-processing script in `slicer-handoff/` works in any slicer with a post-processing field: it copies each exported G-code file to Deja Vu1's Files for Confirm Print. A plugin for OrcaSlicer 2.5 is in `orca-plugin/`. Neither has run inside a real Snapmaker Orca or OrcaSlicer (`docs/engine-support.md`). `docs/slicing-and-models.md` is the full guide to the Slicer's features.
