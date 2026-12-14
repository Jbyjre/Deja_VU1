---
paths:
  - "backend/slicer_bridge.py"
  - "backend/slicer_profiles.py"
  - "backend/slicing_contract.py"
  - "backend/slice_diagnosis.py"
  - "backend/engine_support.py"
  - "backend/process_settings.py"
  - "backend/project_plates.py"
  - "backend/plate_project.py"
  - "backend/colour_map.py"
  - "backend/converter_3mf.py"
  - "backend/model_maker.py"
  - "backend/gcode_tools.py"
  - "backend/layer_planner.py"
  - "backend/sample_files.py"
  - "backend/sample_slicer.py"
  - "backend/safe_zip.py"
  - "backend/engine_installer.py"
  - "backend/slicer_working.py"
  - "frontend/slicer*.js"
  - "frontend/slicer.css"
  - "frontend/u1-plate.js"
  - "frontend/farm.js"
  - "frontend/gcode-view.js"
  - "frontend/layer-stack.js"
  - "frontend/maker.js"
  - "frontend/viewer3d.js"
  - "tools/engine-fixtures.py"
  - "docs/engine-support.md"
  - "docs/slicing-and-models.md"
---

# Slicing, plates and models

Deja Vu1 runs Snapmaker Orca (or OrcaSlicer), AGPL-3.0, as a separate program. It never bundles one,
copies its code or rewrites G-code to fake heights; the Slicer's Engine button downloads Snapmaker's own release into
`<data>/engine/` (below). People read "Slicer"; the module id stays `auto_print`. **The screen is the Slicer** (a sidebar place, Prepare and
Preview parts, `frontend/slicer*.js`; "The Slicer" below). The first Files › Slicing screens remain in the hidden `#legacy-slicing` holder of
`index.html` so scripts that look for their ids still find them; nothing there is shown, and new work goes in the Slicer.

## The engine

- `slicer_bridge.check()` reads stdout, stderr and the exit code (a program that can't load a
  library prints nothing on stdout). Windows builds print `--help` to their own console window, so a
  clean exit with no help line falls back to `_check_by_settings_file` (`--export-settings` must
  write Orca's shape: version, layer_height, nozzle_diameter). `_run` adds CREATE_NO_WINDOW on
  Windows. That fallback read the real v2.4.1 engine's version on Windows 11 (22 November 2026).
- `engine_support.VERIFIED` lists engine builds run for real (Snapmaker_Orca 02.08.01.55 and
  OrcaSlicer 2.4.2 on Linux, Snapmaker Orca v2.4.1 / 01.10.01.50 on Linux and Windows). `docs/engine-support.md` holds the same table (a test fails when
  they differ). Add a row only with a recorded run. Untested never blocks a slice.
- `engine_changed`: a slice waits for a new check when the program's path, size or mtime changed.
- `slice_diagnosis.py` (pure functions): the cause of a failed check or slice from text, exit code,
  start failure or Orca's result codes. `result.json` exists on Linux only, so `orca_code()` maps the unsigned exit code Windows
  reports (4294967196) and the low byte macOS reports (156) back to Orca's number (-100); a negative code is a signal and is never
  converted. `reason_lines()` never returns Orca's own "found error" line, which only announces the exit. A failed slice's whole
  engine output goes to Tester mode (`trace["engine_output"]`, dropped after) and is not kept in memory. `ORCA_FIXES` must cover every code in
  `slicer_bridge.ORCA_ERRORS`. Package names only when checked against Debian and Ubuntu.
- Jobs are printer-scoped, cancellable process groups, at most eight active or waiting. Each carries
  `trace`, `cause`, `stage`; they persist to `<data>/slice-receipts.json`, and an interrupted job
  becomes failed + `interrupted` at start-up. `POST /api/slicer/report` exports one help report with
  home folders as `~`.
- `find_slicers`: usual install folders, one level deep, names containing "orca", no installers,
  nothing run. `slicer_path()` falls back to the same look (`found_elsewhere`, folder listings only, at most
  every 5 minutes; Snapmaker's build first), so a copy the person already has is used as "detected" before the
  app offers a download (24 November 2026: a copy outside Program Files was not found and the owner was asked to
  install it again). `GET /api/slicer/engine` carries `own` (`own_engine()`) for the setup step.
- Engine set-up used to be Files › Slicing "Get ready to slice" (`farm.js` `renderReady`, now in the hidden holder). The Slicer's engine card
  does it: Install, Update, Use my own Snapmaker Orca (`POST /api/slicer/find`, `settings`, `check`), and the time limit per slice. Error texts
  tell people to open the Slicer and press Engine. "Use the stock U1 settings" is `POST /api/slicer/profiles/stock`
  (`slicer_bridge.use_stock_profile`, `slicer_profiles.stock_choice`): Snapmaker's own presets for the
  fitted nozzles, saved as the default, then `testSlice()` slices the sample 3DBenchy. With no heads set
  up it saves four 0.4 mm heads from what the printer reports (else PLA). The catalog counts a preset as
  U1 when its name says U1 or its `compatible_printers` names a Snapmaker U1: the 0.4 mm stock
  materials are "Generic PLA" and so on. The Slicer's slice bar draws a failure's cause (`slicer-preview.js`, **Why?**).
- Evidence: `docs/slicer-workspace-validation.md` (engine output; its plate-editor sections are history), `docs/native-studio-validation.md`,
  `docs/viewer-performance.json`. Real Orca 2.4.2, Snapmaker Orca 02.08.01.55 and Snapmaker Orca v2.4.1 (build 01.10.01.50, the managed download) Linux
  slices are recorded, and so is a Windows 11 run of v2.4.1 (install, slices, a real print; its own arrange and orient crash, exit 3221225477); a macOS engine run is not (`tools/engine-selftest.py` is a run on a computer that has the engine).
- v2.4.1 names itself two ways: `--help` says `01.10.01.50`, its exported settings say `"version": "2.4.1"`, and a Windows engine can only be read
  through the settings file. `engine_support.RELEASE_BUILDS` makes them one build. Its command line refuses a 3MF its own window saved (file
  version 2.4.0.1, exit -24) unless given `--allow-newer-file`: `slice_model` retries once with it after -24 only, and keeps the first outcome if
  the engine answers -2 (an engine without the option). Real-engine rules, measured 22 November 2026: it counts every stored vertex, used or not, when it
  asks whether an instance is inside the plate (outside the plate's width or depth at any height, even under the bed, or above the height: -50; under the
  bed but inside the plate: accepted, then -100), and it loads an object whose components are themselves containers as empty (-50).
  `Unable to create exclude triangles` is printed twice on every run (the U1's `bed_exclude_area = 0x0`); `slice_diagnosis._HARMLESS` keeps it out of "why".
  After -50, -51 or -52 on a 3MF `slicer_bridge.slice_model` adds `project_plates.volume_check` (which object, which edge, how far) to the message.

## The managed engine (`engine_installer.py`)

- `PINNED` holds the SHA-256 and size of the three v2.4.1 downloads (hashed on 21 November 2026); a pinned release is always checked against
  its pin, a newer one against the `digest` GitHub lists, and a file with neither is refused unless `allow_unverified` (recorded as unverified).
  Only https, and only github.com and the `githubusercontent.com` hosts its downloads redirect to. Asset names follow `ASSET_PATTERNS`.
- Install = download to a working folder, unpack to staging (zip with path, size and entry limits; AppImage with `--appimage-extract`, no FUSE; dmg
  mounted read-only), start once to read the version, then rename into place and make current (`_use_it` never overrides a path the user chose).
  A failed or cancelled install leaves the working engine. The managed engine runs with its own `--datadir` (`data_dir_for_engine()`), so the
  user's own Orca is never read or changed. `DEJAVU_ENGINE_FEED` and `DEJAVU_ENGINE_PLATFORM` point tests at a local release server.
- Licence: AGPL-3.0, a separate program, source and licence links in the card. Never copy its plate model, textures or code: `u1-plate.js` draws
  the plate from measurements.

## The Slicer (frontend)

- Load order (`index.html`): `u1-plate.js` (before `viewer3d.js`), then `slicer-cut.js` (pure geometry), `slicer-sequence.js` (pure geometry for printing one object at a time), `slicer-model.js`, `slicer-paintcore.js` (painting maths, no screen), `slicer-scene.js`, `slicer-ui.js`, `slicer-prepare.js`,
  `slicer-cutui.js`, `slicer-paint.js` (the painting tools), `slicer-keys.js`, `slicer-settings.js`, `slicer-filament.js`, `slicer-sets.js`, `slicer-calibrate.js`, `slicer-help.js`, `slicer-sheet.js`, `slicer-estimates.js`, `slicer-path.js`, `slicer-preview.js`, `slicer-order.js` (after the preview: it wraps `SL.onPlateChanged`), `slicer-colours.js` (colours by height, blends and the prime tower), `slicer.js` (boots, `window.Slicer.open/openLocal`);
  `slicer-gcode-worker.js` is the Preview's Web Worker. Styles are all in `slicer.css` (11 px floor; the page's generic `.tab-sub > *` rule gives
  every direct child a 16 px side margin and its own `max-width`, so set widths outright).
- `PlateModel` (slicer-model.js) owns the objects and the 12-number transform (3 rows of turn and scale, then the move; row-vector convention, shared with
  `plate_project.py`); every edit is one undo step. `SliceScene` (slicer-scene.js) draws them and picks with GPU colour IDs. The working profile
  (`slicer_working.py`, `GET/POST /api/slicer/working`, `working/sync-heads`) is the one settings store: the dock's printer, heads and process blocks
  and the full sheet (`slicer-sheet.js`, every setting of `process_settings.py` with `slicer-help.js` words) write to it, and per-head heights go
  through the shared `tool_setup` records. Plate projects are sliced with `--arrange 0 --orient 0` (Deja Vu1 arranges and orients itself).
- **Cut and edited shapes (25 November 2026).** `slicer-cut.js` is pure (no graphics: Node tests it in `tests/slicer_cut_check.js`): `cut(positions, colours, plane)` splits triangles in the
  world, closes each part's flat face (cut edges chained into loops, nesting by even-odd to find holes, holes joined to their outline, ear clipping; a flat corner still gets its triangle of no area,
  or two neighbours' edges would lose their partner) and moves the plane up to 5 microns off any corner so no sliver of zero thickness is made. Cut points are worked out from the end of the
  edge that sorts first, so two triangles sharing an edge agree to the last digit. `PlateModel.cutObject` bakes the transform in (`worldShape` turns a mirrored object's triangles back so they face out),
  makes each kept part an object with the identity transform, `edited: true`, no painted colours (`keepColour: false`) and, for "Cut face down", turns the part (the upper part's cut face looks down already, so
  it is only lowered). **An object whose shape is not in its file is `edited` (cut and split parts): the server only ever builds a plate from library files plus a transform, so
  `SL.sources.ensure` (`slicer-cutui.js`) saves its shape as a binary STL `cut-<16 hex of the bytes>.stl` through `/api/files/upload`, sets `sourceName` and `srcKey`, and `savePlate` and `writeProject` call it first.
  `PlateModel.rows()` gives an edited object with no file the name `''`, never the file it came from, and `savePlate` refuses a plate holding one.** Before 25 November a split sliced every piece as
  the whole original model. `rows(plate, { visibleOnly: true })` leaves hidden objects out of a slice (a hidden copy of a shown file used to print). The Cut panel takes the inspector's place
  (`renderInspector` hands over while `state.tool === 'cut'`), the plane and the cut line are drawn through `SliceScene.overlays`, and the preview line is worked out 120 ms after the plane stops moving.
  Verified (25 November): 23 geometry checks (1,800 random cuts of a sphere, a donut and a star block, all closed with the volumes adding up; 0.19 s for 489,000 triangles), 35 plate-model checks, and the browser
  walk (the saved STL of each part has the cut shape's volume, the slice's plate 3MF names the two cut files and not the model, the parts come back after a reload). **Not verified: a cut plate on the real engine**
  (the sandbox could not download it).
- **Painting (12 December 2026).** N paints colours (heads T0 to T3), L paints supports (here, never here). `slicer-paintcore.js` is pure (Node: `tests/slicer_paint_check.js`): per-triangle
  `Uint8Array`s `o.paint` (0 own head, 1 to 4 = T0 to T3) and `o.supports` (1 enforcer, 2 blocker), the engine's paint code (`encode`, and `viewer3d.paintState` reads a split triangle as the state
  covering most of its area, `finePaint` set), CPU raycast, sphere brush, fill by neighbour angle (180 = the whole connected surface), `subdivide` (each triangle into four, closed, at most 1,500,000),
  `painted3mf` (a 3MF whose triangles carry `paint_color` / `paint_supports`). `slicer-paint.js` adds capture-phase listeners itself (`SL.on` takes no options): a press on the selected object
  paints, on another selects it, on the plate turns the view; Shift erases; Alt and the wheel size the brush. Each stroke is one undo step and copies the array first (snapshots are shallow).
  A painted object is `edited`: `SL.sources.ensure` saves `paint-<16 hex>.3mf` instead of `cut-*.stl`; `writeProject` waits while a painting tool is on (saved on leaving it or on pagehide), so
  pauses between strokes do not fill Files. Support marks show only while L is on; supports painted with supports off get a sentence and "Turn supports on for this object" (`enable_support`), and
  "Only where painted" sets `support_type` to `normal(manual)` or `tree(manual)`. `PlateModel.heads()` counts painted heads (prime tower). A split keeps each piece's paint; a cut drops it.
- **Several plates (12 December 2026).** Up to 16 plates (`MAX_PLATES`), 32 objects each. Opening a 3MF with several build items or plates makes one object per build item (`addItems`,
  `SL.itemMesh`; `row.item` is the index into the file's build list), plate by position on the engine's grid (`viewer3d.bedOf`: plate stride = bed width x 1.2, columns as `plate_project.plate_columns`)
  then by `model_settings.config` membership. Plate names: double-click a tab (`renamePlate`, 60 characters, undo step). A (no selection) arranges every plate and moves what does not fit to the next
  plates (`arrangeSpill`, one undo step). The object panel has "On plate". Ctrl S saves every plate in one 3MF when other plates hold objects (`saveAllPlates`, rows with `plate`, `plates: {count,
  names}`): `plate_project.build` offsets each plate on the grid, lists every plate (empty ones too) in `model_settings.config` and writes `printable_area` and `DejaVu/plate.json` version 2 (`src`
  per row, sources stored once). `project_plates.extract` finds a plate's column count from all plates (it used to count only up to the last plate in use and put plate 3 of 5 off the bed). Slicing
  stays one plate at a time. Browser walk: `tools/slicer-paint-check.js` (`tests/test_slicer_paint_browser.py`). **Not verified: a painted 3MF or a several-plate project in the real engine.**
- Save project (Ctrl S, the download button beside Slice plate): `savePlate` (or `saveAllPlates`) then a download of the 3MF; `viewer3d.js` reads `DejaVu/plate.json` (version 1 or 2) when that file is added again.
- **Pins, dragging the plane and settings kept with a project (13 December 2026).** `cut(positions, colours, plane)` takes `plane.joints = { on: 'lower'|'upper', d, h, gap }`: each flat face region (outline plus holes,
  `capFace` now returns `regions` and `fill(extraHoles)`) gets up to two pins at the points farthest from every edge (a 28 by 28 grid search; clearance at least radius + gap + 1.2 mm, `WALL`; a second pin only at least 2.6 times
  that away), 32-sided cylinders whose foot and socket mouth are holes in the flat face with the same corners, so both parts stay closed. The pin part gains N·πr²·h, the socket part loses N·π(r+gap)²·(h+gap); the result's
  `joints` is `{on, count, spots, why}` (`why: 'nofit'` with plain faces when no spot fits). The Cut panel (`slicer-cutui.js`) has **Join with pins** (off by default; diameter 2 to 20 mm, height 2 to 30, gap 0 to 1, clamped as typed),
  pins stand on the part not laid down (`pinSide`), whole sentences per case, a warning when both parts lie cut face down, and draws the pins on the plane. **The plane drags in the view:** an arrow (`handle`, c ± n·L) and the plane's
  border take a press (capture-phase listeners on the canvas's parent, 14 px and 8 px), the height follows the closest point of the pointer's ray to the line through the plane's centre along its normal. **Settings travel with a
  saved project:** `savePlate`/`saveAllPlates` send `settings` (`SL.sets.current()` in the saved-set format) and `plate_project.build` writes `DejaVu/settings.json` (only the set's own fields, plain JSON, 256 KB at most, the wrong shape
  refused: `_settings_of`); `viewer3d.js` reads it back with the plate and `offerSettings` (`slicer-prepare.js`) offers "Use them" in a message for 15 s, through `SL.sets.clean` (nothing changes until pressed). A print record's Open in Slicer
  opens the plate 3MF the G-code was sliced from (`print_record._with_files` reads the G-code's library note), so a reprint can start from the project with its settings offered back. Checks: `tests/slicer_cut_check.js` (31, eight on pins: closed parts and volumes for boxes, tilted and upright cuts, two blocks, a ring, a face too small),
  `tests/test_plate_project.py` `KeptSettings`, and `tools/slicer-check.js` (pins on the sample Benchy, the drag, settings saved, offered and applied). **Not verified: a pinned cut on the real engine, or printed pins' fit.**
- **Filament by object and the underside view (13 December 2026; SLICER.3's "per-object filament numbers", SLICER.4's "underside view polish").** The Preview reader
  (`slicer-gcode-worker.js`) follows the engine's own object labels (`; printing object <name> id:<n> copy <k>` to `; stop printing object`, the form the real engine wrote
  in `docs/evidence/round-three-engine-output.json`; Klipper's `EXCLUDE_OBJECT_START NAME=` only when a file has no such comments) and returns `objects` (name, id, copy,
  filament per head in mm, nominal time, `lo`/`hi`, the first layer's area as line length times width with the brim apart, and `first`, its box) and `outside` (the prime tower,
  the purge line, a skirt); each move's object is in `c[2]` (0 outside). `slicer-path.js` **By object** shares the header's grams and length per head out by those lengths, so the
  rows add up to the slicer's total; each row shows grams, metres, share, the heads and, once Print cost's prices are read, the filament cost (no electricity). A press picks the
  object out (`pathView.focus`: the shader fades the rest) and centres the view on it; **Object** colours by object (`SliceScene.OBJECT_COLOURS`, eight). A file without labels gets
  a sentence and a button that turns on `gcode_label_objects`. **From underneath** frames the print from below (`setView('bottom', { target, size })`), fades every layer but the
  first (`pathView.under`), offers First layer only, shows **On the bed** (each object's first-layer area, size and brim, the total, the first layer's height and nominal time) and,
  when turned off, puts the camera and the layer range back. The other reading of "per-object filament numbers", a filament setting such as a temperature for one object, is not
  offered (not checked against the engine's per-object settings); giving an object another head, and so another filament, already exists. Checks: `tests/slicer_gcode_check.js`, `tools/slicer-check.js` (By object and From underneath). The same work found two old phone faults, fixed in `slicer.css`: the Preview's panel sits inside `.sl-pv-root`, one level below the page rules for 720 px, so it kept `width: var(--sl-dock)`, which is 0 there (it now stacks under the view), and the Print plate bar squeezed its summary to a 5 px column (it now gets its own line). The scrolling glass panels (`.sl-dock`, `.sl-insp`, `.sl-card`) paint their rim as a border with a two-layer background instead of an `::after`, which scrolled away with the content and drew a line across the panel.
  **Not verified on the real engine:** the per-object sums (the labels are the engine's own form, the stand-in writes them the same way).
- **Colours by height, blends and the prime tower (COLOUR.3, .4, .5; 14 December 2026; `backend/slicer_colours.py` pure, `slicer-colours.js` (`SL.mix`), the Tune group's "Colours by height and blends").**
  Facts read from Snapmaker Orca v2.4.1's source (never copied): the command line takes `--load-custom-gcodes <json>` (`{"mode", "gcodes": [{"type": "ToolChange|PausePrint|ColorChange", "print_z", "extruder", "color", "extra"}]}`)
  and a 3MF may carry `Metadata/custom_gcode_per_layer.xml` (types ColorChange 0, PausePrint 1, ToolChange 2); **a head change by height is applied only while every object prints with one head** (mode MultiAsSingle),
  pauses always; a change lands on the first layer whose middle is past its height. The U1 0.4 preset's pause G-code is `M600`. Blends are the engine's mixed filaments (`mixed_filament_definitions`: rows
  `a,b,enabled,custom,mix,0,m2,u<id>,<pattern>` joined by `;`, a pattern of `1` and `2` per layer, one per ratio in `PATTERNS`); a blended object prints with filament 5, 6, ... (`blend_filament`). Snapmaker advises blending
  one kind of filament, so two materials are refused. `clean()` holds the rules (one head for head changes, no head changes with blends, no change to the head already printing, one change per height, at most 32 changes and
  6 blends) with a sentence each, and `slicer-colours.js` mirrors them as plate problems (`SL.towerProblems`, kind `mix`, `SL.mix.blocking()` holds Slice plate with the reason). `savePlate` sends `colours` (`SL.mix.forSave`); `plate_project.build`
  writes the XML part, `DejaVu/colours.json` (read back by `viewer3d.js` into `colourPlan`) and the blends into `project_settings.config`; `slicer_bridge` writes `colour-changes.json` and a process copy with the blends, passes
  `--load-custom-gcodes`, and after the slice `slicer_colours.check` reads the G-code back (`report["colours"]`, one sentence per change or blend, said by `SL.mix.afterSlice`). A project of several plates keeps one head per object.
  The tower's place (`wipe_tower_x`, `wipe_tower_y`, movable from the card or the full sheet), the head for its walls (`wipe_tower_filament`, with `tower_choice`: the head whose material bonds strongly with every other one
  in Snapmaker's table, `material_bond.table()` served in `GET /api/slicer/working` as `bonding`) and `interlocking_beam` (offered when a pair is only Bondable). The engine prints one tower per plate, so a tower per material
  is not possible; a filament setting such as a temperature for one object is not either (`nozzle_temperature` is a filament setting, never an object's): giving the object another head does it. The stand-in engine honours
  `--load-custom-gcodes` (M600 for a pause, a head change from that layer). Checks: `tests/test_slicer_colour_plan.py` (33: the rules, the engine's JSON and XML, the field order, the prediction, the tower, reading back,
  the plate, a slice through the stand-in), `tools/slicer-colours-check.js` (26, `tests/test_slicer_colours_browser.py`).
- Unbuilt on purpose: seam and fuzzy-skin painting, "Show on the printer" (the twin draws G-code paths only, not meshes), the engine's own
  arrange and orient export (`tools/engine-selftest.py` prints what settles its 3MF convention). The tower is drawn with its left-front corner at `wipe_tower_x`, `wipe_tower_y` (the engine's default 15, 220); the Preview draws what the engine printed.
- Camera and keys (`slicer-scene.js`, `slicer-prepare.js` `onKey`, `slicer-keys.js`) follow Snapmaker Orca's, read from its v2.4.1 source on 22 November 2026: a left drag turns 0.8 degrees a pixel round the
  selection (else every object, else the plate) and keeps that point still on the screen; Ctrl and a left drag turn round the screen's middle; the right and middle buttons pan so what was under the pointer
  follows it; the wheel zooms a tenth a notch towards the pointer (trackpad steps add up); Ctrl 0 to 6 are the views and the six flat ones use an orthographic lens until the next turn; 1 to 4 give the
  selection a head; A, Q, M, R, S, F, U, I, O, Z; arrows move 10 mm (Shift 1, Alt 0.1, Ctrl by the camera); Ctrl C, X, V, K, D, A, Z, Y, I, R, G and Ctrl Shift G; `?` lists them all. Ctrl K clones only
  with a selection, otherwise it stays the app's Find (`onKeyFirst`, bound in the capture phase because `finder.js` runs first). Tab flips Prepare and Preview only while a mouse press gave the 3D view the focus
  (`pointerFocused`), because the canvas is also a keyboard stop. The camera options (zoom to the pointer, swap the buttons, reverse the wheel, turning speed) are Orca's four. Orca's Boolean, seam and
  fuzzy-skin painting, Text, Brim ears and Assemble keys say "not in the Slicer yet" (C is Cut, `slicer-cutui.js`; N and L paint, `slicer-paint.js`). The view is only re-framed for a first model, a new plate and an emptied one.
- Filament per head (`slicer-filament.js`, `slicer-settings.js`, `slicer_working.py`): `state()["filaments"]` lists the engine's filament presets that fit the machine and whose material a head can hold
  (`tool_setup.MATERIALS`; `slicer_profiles.prepare` refuses a preset whose `filament_type` differs from the head's saved material), one row per short name, Snapmaker's first, with `stock: true` on the one
  `stock_rank` would choose for each material. `POST /api/slicer/working` takes `filament_presets` (four names, short or full, or null) and the browser keeps them in `state.preset.filaments`
  (names, not ids: ids follow the engine's folder). A head change bumps `w.headsVersion`, and a `refresh()` that started before it leaves the heads alone (an older read must not undo it).
- Colour per object (`SL.colours` at the end of `slicer-filament.js`): an object's `colour` (hex or null, from its painted
  colours or the inspector's picker) is matched to a head by OKLab distance with the server's bands (`colour_map.py`, close 0.08,
  far 0.18). A head's colour comes from the colour checker's reading, then the printer's loaded filament, then the Slicer's own
  head when it was set (the grey placeholder `#9aa3ae` counts as unknown). `PlateModel.setTools` moves many objects in one undo
  step. `tests/test_slicer_colours.py` runs `tests/slicer_colours_check.js` in Node.
  `printerDiff()` words where a head differs from the printer's own toolhead reading. Nothing here writes to the printer.
  Per-head numbers: `slicer_profiles.FILAMENT_NUMBERS` (13 keys, with pressure advance and retraction length, ranges served as `filament_limits`; the U1's bed temperature is `textured_plate_temp`, because its machine preset's `default_bed_type` is the
  textured plate) go in `material_options`, one dict per head, and each filament row carries the engine's own values as `own`. The browser keeps them in `state.preset.tune` and clears a head's numbers when its material or
  filament changes. The Preview reader (`slicer-gcode-worker.js`) takes its layers from `;LAYER_CHANGE` when the file has any (the start code's purge line is no layer); `tests/test_slicer_gcode.py` runs it in Node.
- **Calibration prints (SLICER.6, 10 December 2026; `backend/calibration.py` pure, `slicer-calibrate.js`, the Tune group's Calibration prints button).** `TESTS` are temperature, flow, pressure advance, retraction and ringing towers
  (Klipper's `TUNING_TOWER`: `value = start + factor * z`, or `start + step_delta * floor(z / step_height)`, from Klipper's own documentation). `plan` gives the numbers, the one command and `slice_hints` (settings for that slice only);
  `model_stl` makes the tower (closed, outward-facing; checked); `apply_to_gcode` writes a comment header and the command before the first line-start `;LAYER_CHANGE` and raises when there is none, which fails the slice with code `calibration`
  and saves nothing. The slice request carries `calibration`; `applyProfile(strict)` overlays the test's process, filament and printer settings **only for the build a slice asks for** (`SL.ensureProfile`), and `endSlice` rebuilds the person's own
  profile (`SL.restoreProfile`), because the server keeps the built profile as its default. The printer's own command list (`GET /api/printer/gcode-help` returns `names` too) decides the "printer lists it" line: Klipper lists only commands registered with a
  description, so only `TUNING_TOWER`, `SET_PRESSURE_ADVANCE`, `SET_VELOCITY_LIMIT` and `SET_RETRACTION` are ever checked (M104, M221, G10 and G11 never appear in it). A plate holding anything but the tower is refused in words. Klipper keeps the tower's
  state until the firmware restarts (the card says so after pressure advance and ringing). `GET /api/slicer/calibration` is in the online demo's recording; the demo card is read-only (`paintDemo`).
- **Print order (SLICER.6, 10 December 2026; `slicer-sequence.js` pure, `slicer-order.js`, the Tune group's Print order button).** The switch is `state.overrides.print_sequence` (`'by object'`; turning it off deletes the override unless the preset itself says by object).
  The engine prints in the model's object order (read from Snapmaker Orca's source, not run), so `savePlate` calls `SL.order.arrange(shownObjects, rows)` and the plate 3MF lists the objects in the order set (`state.order`, every object's id, kept per session only; each plate reads its own).
  The card's check is the engine's own `sequential_print_clearance_valid` on the plate: each outline's gap must be at least the clearance radius, and every object but the last must be no taller than the lid height (the rod height when a later object shares its front-to-back range). The numbers come from
  `GET /api/slicer/working` (`machine.clearance`, read from the machine preset's `machine_facts`) or from what the person typed; a typed number goes in `machine_options` (`slicer_profiles.MACHINE_NUMBERS`, finite 0 to 400) of the working profile and never into saved presets. A missing number
  leaves its check out and the card says so. Problems join `SL.towerProblems` as warnings with the fix `order`; a warning never blocks a slice. Outlines are cached per object and only shifted while an object is moved (`SlicerSequence.shift`). The prime tower combined with by-object printing is
  an `#if 0` check in the engine's source: say nothing about it. **Not run on the real engine.** Checks: `tests/slicer_sequence_check.js`, `tools/order-check.js` (`tests/test_order_browser.py`).
- **A plan from the assistant (CREATE.2, 10 December 2026; `slicer-plan.js`, last Slicer script, loaded after `slicer.js`).** `SlicerPlan.run` drives the Slicer through its own objects, not around them: `SL.openFromLibrary` (a failure is only a toast, so the plate count is checked after), `SL.state.model.clear()` (one undo step, so Ctrl Z brings the objects back),
  `SL.arrange()`, `SL.orient(true)`, `SL.state.overrides[key]` then `SL.settings.save/render/scheduleProfile` and `SL.prepare.afterChange('settings', [])`, and `SL.preview.slicePlate()` for the slice (state `SL.state.slice.state`; waits up to 45 minutes, polling every 500 ms). Without the engine
  it opens the engine card and stops. `send` to the queue posts `{filename}` to `/api/queue/add`; to Confirm Print it calls `Workshop.openConfirm` and fails in words when no dialog opened (no printer). **It cannot start a print.** Stop posts `/api/slicer/jobs/<id>/cancel` without `api()`.
  `SlicerPlan.context()` (only while the Slicer is shown) puts the plate, what blocks a slice, the settings changed from the preset and the last slice into an assistant message. The Slicer's own "Add to the queue" menu item sent `{ file }` and failed every time until 10 December; it sends `filename` now.
  Checks: `tools/plan-check.js` (35, stand-in engine). **Not run: a plan on the real engine.**
- Saved sets (`slicer-sets.js`): a set is the print preset's name, `state.overrides`, the speed, `state.preset.filaments` and `state.preset.tune`, kept in `dejavu1.slicer.sets` (30 at most) and exported as
  `{format: 'deja-vu1-slicer-settings', version: 1, ...}`. An imported file goes through `clean()`: keys must match `[a-z0-9_]` and be in `/api/slicer/schema`, values must be numbers, booleans or short strings, tune
  numbers inside `filament_limits`, the speed held to 50 to 120, the name stripped of control characters and angle brackets; what is dropped is counted and reported. Heads' colours and spools are never in a set.
- Checks: `node tools/slicer-check.js` (140 checks, 16 of them on Cut, 14 on pins, 11 on By object and From underneath and 2 on the phone Preview, the drag and kept settings, saving a part and slicing it, stand-in engine, Chromium at 1366 and 390, light and dark; `tests/test_slicer_browser.py`), `node tools/calibration-check.js` (20; `tests/test_calibration_browser.py`), `node tools/order-check.js` (31; `tests/test_order_browser.py`),
  `tests/slicer_model_check.js` (`tests/test_slicer_model.py`), `tests/test_engine_installer.py`, `tests/test_slicer_working.py`.

## Profiles and per-head heights

- `slicer_profiles.py` finds installed Snapmaker presets (also in the slicer's data folder
  `system/Snapmaker`), resolves parents with cycle and size bounds and writes flattened working
  copies under `slicer-presets/`. Keep system identity for CLI compatibility; inherited
  `printer_settings_id` can be stale.
- `slicing_contract.py`: capable engines get distinct per-head heights. Check the exported schema
  and the executable identity, not version names. Only exact grids are accepted. Startup extrusion
  beyond 270 mm is refused.
- `process_settings.py`: the 122 Orca process settings (names and choices from Orca's
  `PrintConfig.cpp`), served by `GET /api/slicer/schema`.
- `layer_planner.py` and `farm.js` `planLayers()` must stay identical (`tests/test_layer_planner.py`).

## Plates and projects

- `project_plates.py`: select one plate and keep the original. Never feed all plates to the engine
  and assume a zero exit proves correctness.
- `plate_project.py`: keep XML prefixes when moving paths (`requiredextensions` refers to them).
  List every model part in `3D/_rels/3dmodel.model.rels` or Orca imports empty geometry. Sources live
  inside `DejaVu/Sources/`. A build item whose object only lists components (Bambu Studio and Orca projects) is flattened to the mesh objects with the
  transforms combined (`_flatten`; anything it does not understand keeps the old one-level reference), because the engine reads two levels as empty.
  Rows may carry `plate` and `item` (one build item of a 3MF); `plates: {count, names}` makes a project of several plates on the engine's grid (`plate_offset`).
  `compact_vertices` (regex on the XML, never a re-serialise) drops vertices no triangle uses; `project_plates.engine_input` applies it to the
  temporary engine copy of every 3MF, plate or direct, and leaves the library file and untouched meshes byte for byte as they were.
- `colour_map.py`: which filaments a 3MF uses (objects, parts, paint, height ranges) and a head for each; writes a copy using at most
  four. Paint codec per OrcaSlicer's TriangleSelector. **Sharing a head (COLOUR.6, 29 November 2026):** `describe` gives each head a `merged` list (the used filaments that print in the head's colour, each with `distance` and `level` close, near or far by `CLOSE` and `FAR`) and one whole sentence per merged colour in the warnings (`merge_says`); the head prints the colour painted most. `GET /api/colours/plan` adds `distances` (used colours, at most 32), `bands` and `over` (`over_heads`), and the Files panel (`renderColours`, workshop-part4.js) works the cost lines out again after every pick from them, with no new request. Keeping every colour instead (jobs of four, or pauses for a hand swap, 12 December 2026) is `colour_split.py`: see the next point. `tools/colour-plan-check.js` (`tests/test_colour_plan_browser.py`) uploads the five-colour test project and checks the lines at 1366 and 390 px.
- `colour_split.py` (COLOUR.6, 12 December 2026): more colours than heads without merging. `read_layout` gives each object's colour height ranges
  (paint, parts, height ranges, the transform; modifiers and support or negative parts do not count for extent; a floating object is set down,
  a sunk one keeps its place) widened by `margins(config)`; `plan_swaps` chains same-material colours whose ranges do not overlap onto a head
  (the chain freed earliest, so swaps share pauses) and refuses where more than four overlap; `plan_jobs` groups whole objects into the fewest
  jobs of four. `make_swaps` writes the copy through `colour_map.apply(plan, leads, handled)` and `converter_3mf.convert`, with the plan in
  `Metadata/dejavu_hand_swaps.json` (`stored_plan` validates it: z above 0, head 0 to 3, at most 64 pauses, names kept plain). **`slicer_bridge`
  reads the plan before the engine runs and calls `add_pauses` after**: `PAUSE` with a `; Deja Vu1 hand swap k of n at z mm: ...` comment before
  the first layer whose middle (top minus half its height) is above z; a file that already has the comment, has no layers or no layer above a
  pause is refused (`slice_diagnosis` kind `hand_swaps`) and nothing is saved. `plate_project.build` refuses a copy with a plan, because the
  Slicer would rebuild it without the pauses: Files slices it as it is. The pause is the command Moonraker's pause runs (Klipper `pause_resume`);
  **a filament change during such a pause has not been tried on a real U1**, and whether Snapmaker Orca's command line skips a build item marked
  `printable="0"` in a job's copy is unverified. The hand-swap copy adds its own `PAUSE` lines; the Slicer's own changes by height use the engine's list (above).
- Slicer keyboard (`slicer-prepare.js` `onKey`): single keys act only while the stage has focus and no field or sheet is open; Escape closes the sheet, the
  engine card and the why card first; arrows alone orbit. Never rebuild mesh buffers to select another object. Edits mark the Preview stale; a stale
  reply can't accept a new slice.
- `gcode-view.js` (Files and the printer pages) and `slicer-path.js` + `slicer-gcode-worker.js` (the Slicer's Preview): layer index, filters and events. Toolpath segments append mm/s, feature index and
  line number after the original eight values. Nominal time excludes acceleration, heating, macros.
- **Cost, history time, bed range and Print on another U1 (12 December 2026).** `slicer-estimates.js` (`window.SlicerEstimates`, loaded before `slicer-path.js`) holds the pure sums: `cost` repeats `backend/cost_calculator.compute_job_cost` (a head with no price uses `FALLBACK_PRICE_PER_KG`, 20, and the dock says so; `tests/test_slicer_estimates.py` runs both on 4,000 cases through `tests/slicer_estimates_check.js`), `timeFact`/`corrected`/`factWords` read `GET /api/prints/facts` (a time fact needs `MIN_HISTORY` = 3 finished prints, `recall.MIN_PRINTS_FOR_A_FACT`), and `bedRow`/`bedWords` hold a copy of `control_safety.BED_TABLE` and `ALIASES` that a test keeps equal. The dock's `#sl-est` block (`fillEstimates` in `slicer-path.js`) shows "Time by your history" and "Estimated cost" and is drawn again only for the slice that asked (it checks `#sl-est` is still its own box). `bedProblems()` in `slicer-path.js` chains onto `SL.towerProblems` (kind `bedrange`, level `warn`) for the bed and first-layer temperature of every head in use. A nozzle that differs from the machine preset cannot arise here: `slicer_profiles.stock_choice` follows the heads' nozzles and mixed nozzles are already a problem. Print on another U1 (`slicer-preview.js`, More menu item `#sl-m-other`, only with two or more printers) listens for the `dv-fleet` window event, lists the other printers with their state and "no link", and on a pick calls `Workshop.selectPrinter(id, null, true)` then `printPlate()`; `openMenu`, `selectPrinter` and `live` are not globals, only `Workshop` and `currentPrinter` are. The demo's own fleet event replaces the list now and then, so `tools/slicer-check.js` gives a fleet and presses the item in one step.
- `sample_slicer.py` is deliberately simple and says so in every file; the 3DBenchy is CC0.
- `layer-stack.js` (mixed heights: base × N per head) mirrors `slicing_contract.tool_layers`.
- Still incomplete: texture rendering, slicing several plates at once, and AR
  using edited geometry (it uses the source). Contact checks are bounded at 250,000 triangles per
  object; the viewer takes two million per plate.

## Show on the printer and a temperature for one object (14 December 2026)

- **Show on the printer** (the toolbar's Check group) draws the plate's objects on the twin's bed before slicing; see `twin.md`.
- **A temperature for one object:** the engine keeps the nozzle temperature per filament (per head), never per object. The inspector's "A temperature for this object alone" (`tempRow`, `freeHeadFor`, `bindTempRow` in `slicer-prepare.js`) says so and offers **Print it with T<n>**, a head nothing else on the plate uses; once the object is alone on its head it says that head's temperature (Heads) is the object's alone. When every head is in use it says so and offers nothing.

## STEP files, twenty material types and sending a head's filament (14 December 2026)

- **STEP (`backend/step_import.py`, route `POST /api/slicer/step?name=`, modules `auto_print` and `file_library`).** The raw bytes are written to a temporary `model.<ext>` (the person's
  file name never reaches the command line) and the engine runs `--export-stls <dir> <file>` (`PrintConfig.cpp` `export_stls`; `CLI::export_models(IO::STL, ...)` writes one STL per
  object; `Model.cpp` reads STEP through `load_step`), at most `TIMEOUT_SECONDS` 300. The STLs are parsed with `mesh_tools.parse_stl`, held to `MAX_TRIANGLES`, joined into one binary STL
  and saved with `file_library.save(..., origin="step")` under a free name (`stl_name`, never a replacement); several objects come back as one model with words that Split separates them.
  Errors are `StepError` in words (no engine, stopped after the limit, the engine's exit code, no shape). The page sends `.step`/`.stp` there from the Slicer's Add models and drop
  (`slicer-prepare.js` `addStep`, then `openFromLibrary`) and from Files' upload (`workshop-part5.js`); the online demo says it needs the engine. `tests/test_step_import.py` (19, a stand-in
  engine script). **Not run with the real engine.**
- **Material types (`tool_setup.MATERIALS`, 20).** The U1 firmware's `filament_parameters.py` main types (ABS, ASA, PA, PA-CF, PA-GF, PA6-CF, PA6-GF, PAHT-CF, PC, PC-ABS, PEBA, PETG, PETG-CF,
  PLA, PLA-CF, PVA, TPU) plus the engine U1 profile types PETG-GF, PCTG and BVOH. `SET_PRINT_FILAMENT_CONFIG` takes any type (VENDOR and FILAMENT_SUBTYPE needed; the firmware falls
  back to a generic row). `fine_nozzle_refusal` mirrors the firmware's `is_allow_to_print` for a 0.2 mm nozzle (the forbidden list, then any type starting PA or PC or holding -CF or -GF,
  so PCTG too). `slicer-filament.js` and `printroom.js` carry the same list; `tests/test_materials.py` keeps all three equal and checks the engine fixture's types are included.
- **Set on the printer (`slicer-filament.js` `sendRow`, `sendToPrinter`).** In a head's picker, under On the printer: hidden for no colour or an unknown type, a sentence when the printer
  already has it, when it is printing, paused or in error, or when the head has no filament loaded; otherwise a button that posts `/api/printer/control/filament` through `runCommand`
  (the server reads it back: `verified`). The online demo simulates it (`tourControl` `filament`).
