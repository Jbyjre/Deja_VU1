# Slicing engines: what has been run

Deja Vu1 slices with a program you install yourself: Snapmaker Orca or OrcaSlicer
(see [slicing and models](slicing-and-models.md)). This page lists the builds that
were run for real. A row exists only where slices were made with that exact build
on that system and the result is written down in this repository. Any other build
still slices, and the engine card in the Slicer shows which builds have recorded runs.

## Tested

| Engine | Version | System | Shared layer heights | Per-head layer heights | Evidence |
|---|---|---|---|---|---|
| Snapmaker_Orca | 02.08.01.55 | Linux | Tested | Tested, three nozzle pairs | [Snapmaker Orca 02.08.01.55](#snapmaker-orca-02080155-on-linux), recorded 21 October 2026 |
| Snapmaker_Orca | 01.10.01.50 (the v2.4.1 release the Slicer installs) | Linux | Tested | Not available: this build has no per-head height options | [The engine Deja Vu1 installs](#the-engine-deja-vu1-installs), recorded 22 November 2026 |
| Snapmaker_Orca | 01.10.01.50 (the v2.4.1 release the Slicer installs; the Windows engine reads as 2.4.1) | Windows | Tested | Not available: this build has no per-head height options | [The Windows run](#the-windows-run-of-22-november-2026), recorded 22 November 2026 |
| OrcaSlicer | 2.4.2 | Linux | Tested | Not available: this build has no per-head height options, so Deja Vu1 refuses those profiles | [OrcaSlicer 2.4.2](#orcaslicer-242-on-linux) |

The processor type of the Linux runs was not written down.

## Snapmaker Orca 02.08.01.55 on Linux

Recorded 21 October 2026.

A separately installed Linux build identifies itself as **Snapmaker_Orca
02.08.01.55**. Its downloaded release and exact studied commits/licences are in
a private research report. Preset JSON data matched the release's preset
tree; only its README differed. No engine code, assets or presets are distributed
in this MIT application. Linux test libraries were isolated under `/tmp`.

The bridge verified version/help and the exported option schema, then passed
actual physical-head preferences to private working presets. A successful exit
was not sufficient: output was parsed and pre-flight checked.

| Nozzles T0/T1 | Preferred heights | Model deposition levels T0/T1 | Observed Z steps | Pre-flight |
| --- | --- | --- | --- | --- |
| 0.4 / 0.6 mm | 0.14 / 0.28 mm | 179 / 90 | 0.14 / 0.28 mm | Clear |
| 0.4 / 0.8 mm | 0.2 / 0.4 mm | 125 / 63 | 0.2 / 0.4 mm | Clear |
| 0.4 / 0.4 mm | 0.1 / 0.2 mm | 250 / 126 | T1 has one 0.1 mm initial step, then 0.2 mm | Clear |

Native and exported profiles both require the actual engine capability, four physical slots and a valid exact grid. Unsupported preferences are refused.

Actual positive extrusion moves establish these levels; travel, retraction
recovery and labelled non-model operations are excluded. For the first fixture,
T0's 29.2 mm outer-wall move extrudes 0.78276 mm filament for a declared
0.5 × 0.14 mm strand. T1's 29.37 mm move extrudes 1.90954 mm for a
0.63 × 0.28 mm strand. Rounded-rectangle strand area and 1.75 mm filament area
produce the selected 0.98 material flow ratio in both cases. This checks the
extrusion amount, not just comments. First layers can be finer. Internal bridges
also declare a 0.4 mm round strand on T0; that is not a 0.4 mm object-layer step.

The integration intentionally refuses finer coordination grids below a fitted
nozzle minimum, even where the engine's experimental mode can attempt them.
These tests do not establish every geometry, nozzle/material combination, head
clearance or physical print quality.

Other current engine cases:

- All three selected plates from the historical crashing fixture: 125 layers
  each, clear pre-flight. Engine estimates: 11.89 g / 0.336 h on plate 1;
  5.97 g / 0.217 h on plates 2 and 3.
- Two otherwise identical objects with one versus four walls: the one-wall object
  has no inner-wall moves; the four-wall object has 1,489. Object settings reach
  the actual engine, with clear pre-flight.
- Closed 200,000-triangle, 10,000,084-byte sphere: 200 layers, 11.16 g,
  0.286 h predicted printing, 6.1 seconds external engine execution, clear
  pre-flight. Time/grams are engine predictions, not physical measurements.
- Current four-tool mosaic, synthetic layered colour and closed relief fixtures
  all passed the real engine and pre-flight (6, 8 and 16 layers). The mosaic uses
  T0–T3 model extrusion. Synthetic measurements test geometry/process binding only.

The early engine crashes were traced to process normalization without nozzle
context and an obsolete flow marker becoming an empty vector. Working copies
supply that context and migrate verified standard-flow fields. Another crash
came from a source's two-material identity arrays being indexed for four selected
materials; temporary input now reconciles those slots. Original geometry,
per-part settings, paint and source bytes remain unchanged.

The historical X290/X300 failure came from a generic inherited startup sequence.
Tested native U1 startup macros passed unchanged. Known literal out-of-volume
startup extrusion is refused, and full pre-flight still uses 270 mm limits.
Firmware macros and physical purge behaviour remain unverified.

## OrcaSlicer 2.4.2 on Linux

Recorded in October 2026. The figures come from the engine; nothing here was printed.

| Real-engine case | Reported output | Pre-flight |
| --- | --- | --- |
| Closed 200,000-triangle sphere | 200 layers, 11.66 g, 0.336 h; engine processing 5.7 s | Clear |
| Original bracket | 125 layers, 6.62 g, 0.231 h | Clear |
| Two-object, T0/T1 plate | 125 layers, 18.0 g, 0.744 h | Clear |
| Edited plate saved/reopened through browser | 125 layers, 13.04 g, 0.361 h | Clear |
| Four-colour model through plate save-as | 6 layers, 3.13 g, 0.113 h; T0–T3 retained | Clear |
| Layered image with synthetic swatch measurements | 8 layers, 4.08 g, 0.149 h | Clear; physical colours unverified |
| Heightmap relief | 29 layers, 3.47 g, 0.114 h | Clear |
| Single-plate Bambu-style and Elegoo-style conversions | Each 125 layers, 6.4 g, 0.229 h with installed U1 settings | Clear |
| Mixed 0.4/0.6 mm, common 0.2 mm layers | 8 layers, 5.15 g, 0.161 h | **Blocked:** preset startup extrudes at X290 |
| Converted three-plate fixture | Engine crashed with signal 11 | No output accepted |

Times and grams above are engine-reported estimates. They are not measured
printer duration or weight. Different profiles/geometry produce different
numbers. The mixed-nozzle output must not be printed or bypass the bounds check.

## Next to record

- macOS builds, and the Windows builds of any release other than v2.4.1. On Windows, the engine check
  reads the version from the engine's settings file because the engine prints `--help` to a console
  window; the v2.4.1 build was read that way on 22 November 2026.
- Other versions of Snapmaker Orca and OrcaSlicer, including newer releases.
- Other slicers.

## Slicer plugins and the hand-off script

- **OrcaSlicer plugins (read on 11 December 2026).** OrcaSlicer 2.5 has a plugin system. OrcaSlicer's own wiki describes it
  (the plugin system overview, the plugin development guide and the plugin pages for getting started, types and the cloud): a plugin is a Python
  program that runs inside an interpreter built into OrcaSlicer and sees OrcaSlicer only through a module called `orca`. A permission system
  asks before a plugin touches files outside its folder, goes online or starts another program, remembers the answer per plugin and asks again
  after each reinstall. The wiki says plainly that it is a permission system and not a sandbox. The release notes for 2.5.0 to 2.5.1 were read
  as news coverage, not from the release page itself.
- **Snapmaker Orca and plugins.** The newest release notes on Snapmaker's wiki are V2.4.2 (the page for V2.4.3 does not exist). Neither V2.4.2 nor
  V2.4.1 mentions plugins, Python, extensions or scripts, so no plugin system was found in Snapmaker Orca. Not verified: Snapmaker's GitHub
  release list could not be opened from here (the sandbox refuses that host), so a release newer than V2.4.2 is not ruled out, and Snapmaker Orca's
  source was not searched for the plugin code.
- **Which licence a plugin carries.** The licence file of OrcaSlicer and of Snapmaker Orca is the GNU Affero General Public License 3. None of
  the OrcaSlicer plugin pages read states a licence a plugin must use. The Free Software Foundation's FAQ answers the general question this way
  (read as search-result text, because gnu.org itself could not be opened from here): when a program and its plug-in form one combined program,
  the plug-in must be under the GPL or a GPL-compatible free licence and come with its source; when they are separate programs, the main program
  sets no licence requirement; plug-ins that call each other's functions and share data are, in the FSF's belief, one program, and communication
  limited to starting a program with options and waiting for it is a borderline case. An OrcaSlicer plugin runs inside OrcaSlicer's own interpreter
  and calls its `orca` module, which is the combined side of that description. That reading is Deja Vu1's, not a legal opinion, and it is why
  the plugin folder carries its own licence.
- **The Deja Vu1 plugin for OrcaSlicer** (`orca-plugin/`, AGPL-3.0 for that folder alone, 14 December 2026): a panel docked beside the 3D view
  with each printer's state, progress and heads from Deja Vu1, and a post-processing step that copies each export into Deja Vu1's Files and
  shows Confirm Print's verdict in a message (the export is never changed and always finishes). Written against OrcaSlicer's plugin developer
  pages (the `orca` module, `orca.host.ui.create_dock_panel`, a slicing-pipeline capability at `psGCodePostProcess`, `orca.request_permissions`).
  `tests/test_orca_plugin.py` runs it with a stand-in `orca` module and against a real Deja Vu1 server; it has not run inside a real OrcaSlicer.
- **The hand-off script** (`slicer-handoff/`) works in any slicer with a post-processing field: it copies each
  exported G-code file to Deja Vu1's Files for Confirm Print. Run by hand against Deja Vu1 on 25 November 2026;
  not yet run from inside Snapmaker Orca or OrcaSlicer.

## Reported, not yet explained

- **Snapmaker Orca 2.4.1 on Windows 11** (a tester's computer, November 2026): a slice ended with exit
  code 4294967196, which is Orca's own error number -100 (Windows reports a negative exit code as an
  unsigned 32-bit number; macOS and Linux report its low byte, 156). In Orca's command-line source -100
  is the slicing error, raised for example when a plate has empty layers or overlapping toolpaths, and
  Orca writes `result.json` only on Linux, so on Windows the exit code and the printed text are all there
  is. That report kept only Orca's closing line (`Slic3r::CLI::run found error`), which announces the
  exit and does not say why, so the cause of that failure was not known then. A Linux run of the same release on 22 November 2026 produced the same code (-100) and the same
  engine message ("Object can't be printed for empty layer") for the cause described under "What was run" above, and the fix is in; the Windows
  report is probably the same fault, but no Windows run has confirmed it. Deja Vu1 now maps the exit code
  back to -100, shows the lines Orca printed before its closing line, and keeps the engine's whole
  output in the tester report. A Windows run with the fixed app slices (see below).
- **Snapmaker Orca 2.4.1 on Windows 11, "Nothing to slice"** (a tester's computer, 22 November 2026): a plate with one model that sat inside
  the plate on screen ended with exit code 4294967246, which is Orca's number -50 (no model fully inside the print volume). The output held two
  `Unable to create exclude triangles` lines. The same release prints those on every Linux run, slices that work included, because the U1's
  printer preset lists one excluded area with a single point (`bed_exclude_area = 0x0`), so they are not the cause. The model from that report was
  not available here, so its cause is not confirmed. Two causes were reproduced on the same release on Linux with the real engine, each ending with
  the same code and the same message, and both are fixed: a 3MF source that stores one point no triangle uses, outside the plate (the engine
  measures every stored point; a point outside the plate's width or depth fails at any height, even under the bed, and a point above the height
  limit fails too, while a point under the bed but inside the plate is accepted and the slice then fails with -100), and a plate built from a
  source in Bambu Studio's layout, where the build item names an object that only lists components (the engine loads that as empty). The same
  engine also refuses a 3MF its own window saved: the file says 2.4.0.1 and the engine is build 01.10.01.50, so its version check stops with -24
  unless it is given `--allow-newer-file`.

These builds slice like the tested ones. A row gets added once someone records a run. If a slice
fails, the message names the cause and what to try
([when the engine check or a slice fails](slicing-and-models.md#when-the-engine-check-or-a-slice-fails)).

## The engine Deja Vu1 installs

The Slicer's **Install engine** button downloads Snapmaker's own release and nothing else. What that means, and what has and has not been run:

- **Which file.** The newest stable release of `Snapmaker/OrcaSlicer` for this computer, chosen by name from the release's own file list:
  `Snapmaker_Orca_Linux_AppImage_Ubuntu2404_V<version>.AppImage` (64-bit Intel and AMD Linux only; Snapmaker publishes no ARM build),
  `Snapmaker_Orca_Windows_V<version>_portable.zip` or `Snapmaker_Orca_Mac_universal_V<version>.dmg`. Only https, and only github.com and
  the `githubusercontent.com` hosts its downloads redirect to.
- **Is it the file Snapmaker published.** For v2.4.1 the files were downloaded and hashed on 21 November 2026 and their SHA-256 values are
  recorded in `backend/engine_installer.py` (`PINNED`): Linux 137,423,352 bytes `2b5117e2…cc06`, Windows 175,353,541 bytes `1f002e21…8c9d`,
  macOS 274,143,110 bytes `7a590830…815f`. A pinned release is always checked against the pin, even if a release list says otherwise. A newer
  release is checked against the `digest` GitHub lists for the file. With neither, the file is refused unless you press **Install anyway**, and
  it is recorded as unverified. Size is checked too.
- **How it is installed.** Downloaded to a working folder, unpacked into a staging folder (the Windows zip with path, size and entry limits;
  the Linux AppImage with its own `--appimage-extract`, which needs no FUSE; the macOS disk image mounted read-only and the app copied out),
  started once to read its version, and only then renamed into place and made current. A failed or cancelled install leaves the engine that
  worked. Under `<data>/engine/`; slicing with it uses `--datadir <data>/engine/engine-data`, so a Snapmaker Orca or OrcaSlicer you installed is
  never read or changed.
- **What was run.** `tests/test_engine_installer.py` runs the whole install (download, checksum, unpack, check, update, cancel, a bad
  archive, a bad engine, a wrong or missing checksum) against a local stand-in release server and a stand-in engine. The real files were
  downloaded and hashed, and the Windows zip's contents were listed (`snapmaker-orca.exe` at the top of `Snapmaker_Orca_Windows_V2.4.1_portable`,
  its `resources/profiles/Snapmaker` presets, 11,333 files, about 396 MB unpacked). **The real engine was first run on 22 November 2026**, on Ubuntu 24.04 (Linux, 64-bit Intel): the Linux AppImage
  (137,423,352 bytes, SHA-256 equal to the pin) unpacked with `--appimage-extract` to a `bin/snapmaker-orca` program, which needed
  `libwebkit2gtk-4.1-0` and `libegl1` installed before it would start (the missing-library advice names these), then printed `Snapmaker_Orca-01.10.01.50`
  as its version. `python3 tools/engine-selftest.py` ran 9 of 9 steps: help line, the engine's U1 presets (8 print presets, machine
  `Snapmaker U1 (0.4 nozzle)`), the working profile, a slice of the 3DBenchy through the app's plate project (240 layers, 0.53 h, 12.08 g, in 6.4 s),
  the line types the Preview reads, and the engine's own arrange and orient exports. The gear, the vase and the bracket sliced the same way. That
  run found a fault in Deja Vu1 itself: the plate project stored every triangle with three private corners, which the engine read as a surface in loose
  pieces ("empty layer between 0 and 2.05", exit code -100), so everything except a part with whole-number corners failed to slice. Triangles
  that meet now share their corners (`tests/test_plate_project.py`). In the engine's exported arrange and orient the Benchy's origin sits at the middle
  of its height (z 24.0 for 48 mm). **Not run:** the macOS install, and the installer's own download and unpack on Linux (the run
  fetched the same file by hand because the release list's address was not reachable from that sandbox).
- <a id="the-windows-run-of-22-november-2026"></a>**The Windows run of 22 November 2026.** The Slicer's Install engine button downloaded and
  installed the v2.4.1 Windows zip on Windows 11 (175 MB at about 6 MB a second, 4 minutes 3 seconds in all, about 3.5 minutes of it unpacking, with
  the checksum pinned). The engine read as 2.4.1 through its settings file. It sliced the 3DBenchy in 12.7 s, a 20 mm cube (100 layers, 9 minutes,
  3.9 g) and two 16 mm cubes (80 layers, 33 minutes, 11.6 g); the first slice after the install said "engine not ready" until the page was reloaded
  (fixed in the version after 0.20.38). The two-cube plate printed to the end on a real U1. An unreadable file and a model bigger than the U1 were
  refused in words. `python3 tools/engine-selftest.py` passed 7 of 9 steps: the engine's own arrange and orient crashed with exit code 3221225477.
  The app does not use them (it arranges and orients itself and slices plate projects with `--arrange 0 --orient 0`), so slicing is not affected.
  The cause of the crash is not known.
- **The plate's drawing.** Snapmaker Orca ships the U1's plate model and texture under the AGPL-3.0, so Deja Vu1 does not copy them. It draws its
  own plate from measurements of the engine's bed model (a 0.5 mm sheet, 276 × 293 mm, a straight back edge, straight sides and a narrower front
  edge that widens through chamfers; the printable area is 270 × 270 mm from x 0.5, y 1; 270.05 mm tall) with its own lettering, ruler and
  brackets. The printer's name is shown because the real plate carries it; it says nothing about who made Deja Vu1.
- **The prime tower's place.** The Slicer draws the tower with its left-front corner at the engine's default (x 15, y 220 mm), the convention
  Orca inherited from PrusaSlicer. The Preview draws the tower the engine really printed; a difference between the two would be a bug to report.

## What the app does about it

- The engine check (run by the Slicer the first time it finds an engine, and by the engine card) reads the
  engine's version and shows "Tested" for a recorded build, or "Ready to slice" with the builds that have
  recorded runs.
- The v2.4.1 release names itself two ways: `--help` prints `Snapmaker_Orca-01.10.01.50` and the settings file it exports says
  `"version": "2.4.1"`. A Windows engine can only be read through the settings file, so the support table treats the two as one build
  (`engine_support.RELEASE_BUILDS`). A Windows engine of that release reads as "Tested: this exact build has sliced on Windows", a macOS one as
  "Ready to slice. This build's recorded runs are on Linux and Windows; macOS is next", and a different version still reads as another version.
- A 3MF reaches the engine as a temporary copy. Points no triangle uses are left out of it, a plate built from a project that nests its parts
  points at the parts themselves, and a project the engine refuses as too new (-24) is tried once more with `--allow-newer-file`. If the
  engine does not know that option, the first message stays. The library file is never changed.
- When the engine finds no model inside the plate (-50, -51 or -52) the message measures the plate itself: which object reaches past which
  edge and by how much, or how tall it is against the printer's limit. It no longer says to add a model to a plate that has one.
- A slice waits for a new check when the engine program was updated, replaced or
  swapped for another since the last check. Deja Vu1 never slices with a program
  whose version it has not read since the file changed.
- A profile with different heights per head is refused unless the engine's own
  exported options show it supports them. There is no fallback to one shared height.

## The standard fixtures

Each fixture passes when the engine exits cleanly, writes G-code with printable
layers and filament use, and pre-flight does not block it.

| Fixture | What it checks |
|---|---|
| `spur_gear_24t.stl` | A small gear: the quick check |
| `twisted_vase.stl` | Curved walls and a spiral |
| `3dbenchy.stl` | The 3DBenchy, 60,000 triangles: a heavier model |

One command runs all three on any system with Python and the engine installed,
using the engine's own U1 presets exported as JSON files. It works in a throw-away
folder and never touches your settings or library:

```bash
python3 tools/engine-fixtures.py --engine /path/to/engine \
    --machine "Snapmaker U1 (0.4 nozzle).json" --process "0.20mm Standard.json" \
    --filament "Generic PLA.json" --json result.json
```

It prints PASS or FAIL for each fixture, why a fixture failed, and a line for the
table above. The test suite runs the tool against a stand-in engine, which proves
the tool and not any build.

## Adding a row

1. Run the fixtures with the build on that system, or slice a sample model in
   the app and press **Copy report**.
2. Add the row to the table above and to `VERIFIED` in `backend/engine_support.py`,
   with the file that records the result as its evidence. A test fails if the two
   lists differ.
3. Say what was not covered. A passing fixture is a slice that came out, not a
   print on a U1.
