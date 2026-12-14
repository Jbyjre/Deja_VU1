---
paths:
  - "frontend/twin3d.js"
  - "frontend/twin3d-part1.js"
  - "frontend/twin3d-part2.js"
  - "frontend/twin3d-part3.js"
  - "frontend/twin3d-scene.js"
  - "frontend/workshop.js"
  - "backend/print_preview.py"
  - "tests/test_twin_sync.py"
---

# The digital twin

- `twin3d.js` + `twin3d-scene.js`: WebGL 2, no library. A realistic model and an engineering drawing
  made from the same geometry. The print is drawn in (`setPrint`, clipped per layer); case modes
  closed / glass / open (`setCaseMode`); options (`setOptions`: print, rest, tags, spin). Driven by
  workshop.js (`setTwinMode`, `queueTwin`); the SVG `drawTwin` is the fallback without WebGL 2.
- **Where the code is (12 December 2026):** `twin3d-part1.js` shapes, materials, maths and the textures; `twin3d-part2.js` the print
  (`setPrint`), the G-code playhead (`follow`), moving filament and heads (`stepFx`, `placeOf`) and everything drawn each frame
  (`liveScene`, `screenUpdate`); `twin3d-part3.js` the tags (`renderTags`), the engineering drawing (`renderDrawing`, `drawSheet`)
  and `pickAt`; `twin3d.js` the setup, `render` and `adaptQuality`, pointer and keyboard input, views and the public calls. Parts 2
  and 3 run inside each twin through `install(shared)`; a part reads `shared.state` and writes `shared.print`, which are
  `create()`'s own variables (see frontend.md, "Split files"). Search the family before editing: `grep -n "function liveScene" frontend/twin3d*.js`.
- Shape from Snapmaker's product photos of the production U1 and the plate size from Snapmaker's
  Orca profile (276 × 293 mm); facts only, no files (that repository is AGPL). Body about
  456 × 499 × 458 mm (`BODY`), side pockets (`HUB`) hold the spools so 584 mm overall fits. Dock
  spacing, gantry heights and inside layout are estimates, and the card says so.
- The gantry runs `GANTRY_DY` in front of the head it carries, so the nozzle sits at the G-code
  position. The plate follows Snapmaker's shop photo of the textured PEI plate (`plateArt`).
- Two surfaces at one height flicker while the model turns: the frame's base plate stops 1.5 mm
  under the case's inside floor (40 mm). Measure flicker by turning 2 px at a time and comparing
  frames.
- `print_preview.py` (`GET /api/print/preview`): outer walls, top surfaces, supports and the prime tower per head and object
  from the print's own G-code (`walls`, `fill`, `support`, `tower`, each with `_t` times; `kinds` counts the paths of each), delta-encoded,
  cached per file version, with nominal times and a byte-to-time `timeline`. Inner walls and sparse infill are left out on purpose: they cannot
  be seen from outside, and the budgets (`MAX_SUPPORT_POINTS`, `MAX_TOWER_POINTS`, the wall and fill ones) are kept apart so a big support
  never thins the walls. Byte offsets count bytes: decode with `surrogateescape`, never `replace`.
- `Twin3D.sync` follows the G-code between Klipper readings and re-syncs on each
  (`tests/test_twin_sync.py`, run in Node). workshop.js moves the nozzle with a critically damped
  spring (`SPRING_W`) so 4 Hz readings don't make it step.
- Measure frame time before and after any change to drawing (headless Chromium uses software WebGL).
- Layers and file reads: `print_preview.for_current` downloads a real printer's file even when Moonraker
  has no metadata for it yet (the metadata only decides the cache key); a failed read answers `reason` and
  `retry_s`, and `syncTwinPrint` retries with a back-off and shows the reason in `#twin-sync`. The outline
  fallback is see-through. Without the layers the head only eases toward 4 Hz readings, so check the
  card's sync line before judging how the twin moves.
- **The layer slider (TWIN.2, 9 December 2026; `twin-layers.js`, `twin-layers.css`, `#twin-layers` in the twin card):** a glass strip above the quiet line, shown when
  the file's layers are known (two or more). `TwinLayers.read(info, height)` (pure, `tests/test_twin_layers.py`) says "Layer 72 of 240, 14.40 mm." while following the printer
  and "Layer 30 of 240, 6.00 mm. The printer is at layer 72." when a person looks at an earlier one; `viewFor` returns null at or past the layer being laid, so the slider's
  end hands the picture back, and so does Back to live. The three calls it uses are `setLayerView(n)`, `layerInfo()` (`{count, live, view}`) and `layerHeight(n)`:
  a viewed layer sets the clip height to that layer's top and stops the playhead animation; it never sends anything to the printer. `setPrint` resets the view.
  **The live layer is counted from the height the twin draws** (the head's height while it follows the file), not from the printer's own counter: on a real printer they
  agree, on a practice printer the simulation's counter runs straight with progress while the twin follows the file's own timing, so the two can differ there (known, not changed).
  **A file of any size (TWIN.2, 11 December 2026):** a real printer's file up to `INLINE_FILE_BYTES` (32 MB) is still read in the request, exactly as before; a bigger one, or one whose size
  the printer does not give, is read by a background job (`preview_reader.py`, one per file name and version, run inside `use_printer`) that streams it in 64 KB pieces
  (`MoonrakerPrinter.stream_gcode`, `HttpTransport.stream`) and never holds it whole. Until the layers are ready `GET /api/print/preview` answers `{file, reason, retry_s: 5, reading: {bytes, total, percent}}` and the
  page keeps asking every 5 s (`workshop-part1.js` resets its back-off on `reading`), showing the progress in the quiet line (`twin-sure.js`, `loading` with `layersWhy`). A newer file on the same printer stops an older job;
  a failed read answers its reason and is tried again after `FAILURE_RETRY_SECONDS` (20 s); past `MAX_STREAM_BYTES` (8 GiB) nothing is read and the reason says so; a file whose version is unknown is never cached.
  `print_preview.build_lines(lines, bounded=True)` is the streamed parser (`build(text)` is the same code on all the text): `preview_store.Kept` holds each kind's paths in flat arrays (24 bytes a point), thinned as
  they arrive; a kind past `WORK_FACTOR` (8) times its budget is thinned to a looser tolerance (up to `LOOSEST`, the loosest the whole-text read ever uses), then keeps only every 2nd, 4th ... up to every 64th layer
  (`Kept.thin_layers`, `MAX_LAYER_STEP`) before it is left out whole; top surfaces stay all or nothing. The answer says `simplified: true` and the quiet line adds "simplified because it is so long". Where the whole-text read would
  leave a kind out, a streamed read draws it on fewer layers: the two answers are identical for a file that fits (`tests/test_preview_big.py` proves it on every sample file and a two-colour file in three piece sizes; by hand on 11 December 2026 a 21 MB generated file gave the same answer both ways).
  Measured on generated files, not a printer: 250 MB in 48 s (5.3 MB/s), peak memory 64 MB (it was 234 MB before the pre-squeeze before the answer is made), 600 MB in 112 s. A real U1 serving a huge file during a print is untested.
  `tools/twin-layers-check.js` (`tests/test_twin_layers_browser.py`) drives it and wraps the drawing calls to prove supports and the tower reach the picture.
- Where the head is drawn (`drawnPosition`): exact once X and Y are homed; before that the place it was last
  seen (`dejavu1.twin-last-head`, per printer), else the middle marked "position unknown". The head's tag
  (`l.say`) says printing, paused, on carriage, homing, last known position or position unknown. Never print
  Klipper's made-up numbers while unhomed.
- Homing (`Twin3D.homing`, pure, `tests/test_twin_homing.py`): a homing move starts from a position Klipper makes
  up past the far end of the axis (endstop plus or minus 1.5 times the travel) with the axis already marked homed,
  so drawing the reading threw the bed to the bottom on Home. A reading outside the axis starts an offset that
  keeps the axis where it was drawn and moves it by the reported motion; a sudden jump back inside the axis
  (Klipper setting the endstop position), 2 s still inside it, or 3 minutes ends it. The readout says Homing.
  Checked against a stand-in replaying that sequence, and watched on a real U1 on 22 November 2026 (Home all and Home X, Y, Z one by one: the labels read
  "homing" then "on carriage" while the camera showed the head move; Home X also homes Y on that printer, which reports "xy").
- Extrusion: the bead and halo at the nozzle (`dyn.bead`, `dyn.halo`, marked `rest: true` so the drawing
  skips them) show while `extruding`: the file's own stretches (`timeline.extrusion`) when it is followed,
  else the printer's `sync.extruding`.
- Motion from readings (`Twin3D.fx`, pure and tested in `tests/test_twin_fx.py`): filament dashes (`kind: 'flow'`
  over each tube and each spool-to-feeder strand, `tube(..., along)` gives UV.x in mm) run at the working head's
  `state.extruder_velocity` (motion_report `live_extruder_velocity`, signed; 2 mm/s while a simulated print lays
  plastic); the spool turns by length over a 65 mm radius (`rot` uniform, six windows on the flanges); the four
  belt strands (`kind: 'belt'`) run A = x + y and B = x - y of the drawn head; the chamber light is
  `tuning.leds` (cavity LED RGBW) added to what sits inside the case (`uLamp`); a faulted head's LED pulses.
  The printer reports no feeder speed: a load or an unload (a `tuning.runout` sensor change, else
  `filament_loaded`) is a 6 to 7 s push or pull at about
  25 mm/s, labelled as typical on the card. **The Feed button starts nothing in the picture by itself** (TWIN.1, 9 December 2026: the old
  `twinFeed` pre-animated a push the printer might refuse); the picture moves only when a reading changes, and a refusal is shown in words. A purge strand hangs from the nozzle only while the printer's own
  extruder speed is above zero and nothing prints.
- A head slides between its dock and the carriage (0.35 s) only when the carriage is within 70 mm of that
  dock, else it changes place at once; the optional click (Show menu, off by default) is synthesised in
  Web Audio. `prefers-reduced-motion` freezes dashes, spools and slides. Animation redraws go through
  `queueTwin` (`twin.model.moving()`), never a bare `requestAnimationFrame`: that starved the page (0.5 fps
  in software graphics) before it was routed there.
- To test the twin without a printer, run `tests/fake_moonraker.py` through a real G-code file and watch the
  card in Chromium (see printer-link.md). Frame time with the bead is the same as without it.
- Sharpness (`twin3d.js` `render`, `adaptQuality`, `resize`): a picture that is still (nothing following, moving, dragged, gliding or turning: `nothingMoves`)
  is always drawn at full size (the device pixel ratio up to 2). A run of frames steps down only on a slow median (over 100 ms across five), never below 0.5, and
  climbs back after 1.5 s when the next step would still be cheap; one full-size frame is drawn 450 ms after a run ends. The first three frames are start-up (shaders,
  geometry) and are not counted. A full-size frame that costs over 350 ms in a run, or over 1000 ms for a still picture, is not tried again for a minute (software
  drawing). It used to drop to 0.34 on the first slow measure and recover only while redrawing, so a quiet view stayed grainy.
- Size changes: the twin draws again on a change of its canvas size except while a divider is dragged (`html.is-resizing`); it draws once on the page's resize
  notice after the drag. The turntable draws no faster than 2.5 times its draw cost (`drawMs`) allows, and the Printer screen does not start it where drawing is in
  software (`Cockpit.software()`; `tools/testfix-check.js --only freeze`).
- Framing and tags (21 November): `resize()` reads `--twin-fit`, `--twin-dx` and `--twin-dy` from the element the twin sits in (`fit`), and `matrices()` applies them (a scale of the
  distance and a shift in clip space, so views, picks and tags all agree); the Printer screen's room and the opening scene's layer set them, a sheet sets none. Tags (`renderTags`) show
  the temperature next to the name (`tagTemp`, in the person's unit through `formatTemp`) for each head and, from `labels`, for `bed` and `chamber`; a tag has a leader line to its part
  (`.t3-tag::before/::after`). The studio colours behind the printer (`bgTop`, `bgBot` in `render()`) are the room's cool neutral, light and dark.
- Borrowing: sheets (deck.js) and the opening scene (intro.js) dock the shared `#twin-card` elsewhere and hand it back; `Panes.dock()` leaves it alone while it sits in
  `.cp-sheet`.

## How sure the twin is, and touching it (TWIN.4 and TWIN.3, 9 December 2026)

- **One quiet line (`twin-sure.js`, `TwinSure.say/ago/clock`; `#twin-sync` in `workshop-part1.js` `renderSync`):** a glass pill at the bottom centre says what the picture is
  built from: the printer's own G-code layers, an outline only (`twin.layers`, `twin.layersWhy`), how old the last reading is (`twin.lastLiveAt`, set in `workshop-part2.js`), or a practice printer. It
  never claims more than it knows; the words are whole sentences. It hides while a part's card is open on a narrow picture. `tests/test_twin_sure.py`.
- **Touch the twin (`twin-touch.js`, `twin-touch.css`, `TwinTouch`):** pressing a part opens a small glass card beside it: a head (`head:T0`), its spool (`spool:T0`), the bed (`bed`), the chamber (`chamber`) or an
  object on the plate (`obj:NAME`). `view(id, state, ctx)` and `plan(id, controlId, value, state, ctx)` are pure (what the card shows, and the exact route and body a control sends) and run in Node
  (`tests/test_twin_touch.py` also checks every route and field against `_CONTROL_ACTIONS` in `backend/app_part1.py`). Every control goes through `runCommand`, so the printer's own answer decides what shows; a
  control that cannot work says why in words (a print is running, the printer is not answering or reports an error, a head has a fault, no runout sensor is listed). Loading filament and Skip object ask first.
  The head on the carriage also has **Push** and **Pull back** (13 December 2026: `extrude` and `extrude-off`, 1 to 100 mm at 5 mm/s through `/api/printer/control/extrude`): held while a print runs and while the head is under 170 °C unless the printer says `can_extrude`, with the reason in words. **Unload filament** (14 December 2026) runs the printer's own unload macro found by name in `GET /api/printer/macros` (`unloadMacro`: a name with UNLOAD, not a hidden `_` one, UNLOAD_FILAMENT first; a setting named EXTRUDER, TOOL, TOOLHEAD, T, HEAD or INDEX gets the head's number) through `/api/printer/control/macro`, held during a print and when the head reports no filament; `workshop-part2.js` reads the list when a head is touched (`touchMacros`, 30 s per printer) and hands it over as `touchContext.macros`. A printer that lists none keeps the link to its own buttons (`go: 'macros'`); no macro name is assumed.
  Heat values are typed in the person's unit and sent in °C within 300 (head) and 120 (bed). The chamber light writes the LED that matches cavity or chamber with all four channels. **The card sits
  where nothing else is**: `place()` tries eight spots around the part, then scans the whole picture nearest-first, and a spot is free only if nine probes land on the picture itself (`elementFromPoint`;
  a message toast never counts) and no other reading's tag lies under it; under 560 px wide it is a bottom sheet (`.tt-sheet`).
- **Parts that can be picked** (`pickAt` in `twin3d-part3.js`): bed 2, chamber light bars 3 (new, `pick: 'chamber'`), heads 10 to 13, spools 20 to 23 (now `spool:T0`), objects 40 and up. The light bars sit behind the closed case, so the
  chamber is usually reached by its tag. **The tags are buttons** (`role="button"`, Tab, Enter or Space, `aria-pressed`, a 24 px minimum height); a tag wholly outside the picture (the twin in a small sheet) is
  `aria-hidden` with `tabindex="-1"`. `anchorOf(id)` and `onDraw(fn)` hand the card the part's place in pixels. `cockpit.js` still opens the twin sheet for a bare press on the picture; a press that only closes a card
  does nothing more; the turntable stops while a card is open, hovered or focused.
- Check: `node tools/twin-touch-check.js` (`--only phone`, `--shots <folder>`) on demo data at 1366 light, 1366 dark and 390 px.

## A head that is due for care (CARE.1, 10 December 2026)

- `twin.model.setHeadCare(m)` (twin3d.js, beside `setBedMesh`) takes `{ T0: 'overdue' | 'due_soon', ... }` (any other value, or nothing, clears the head's mark). The head's tag (`renderTags`) then carries the class `care`, a small
  `<em class="t3-care">` reading "care overdue" or "care due soon", and the tag width counts `3 + care.length` characters so the words are never cut. A head with a status that is `ok` or `unrecorded` is never marked: the twin only says
  what the Head care sheet says. `HeadCare.marks(data)` makes the map and `HeadCare.twin(model)` is handed the model by `workshop-part2.js` (as `MeshCare` and `TwinLayers` are; a script never looks for `twin` itself). Styles: `.t3-care` at the end of `glass.css`.
  A label with less than half of it in the picture is taken out of the tab order, as for the mesh.

## The bed mesh on the plate (CARE.2, 10 December 2026)

- `twin.model.setBedMesh(mesh, colour)` (twin3d.js) redraws `tex.plate` from `plateArt(mesh, colour)`; `null` takes it off. `paintMesh` (twin3d-part1.js) draws one pixel a point stretched over the area the printer probed, each point's centre where it was measured (`mesh_min`, `mesh_max`
  from the printer, 2 px a millimetre, the plate's centre `PLATE_AT` = `bc` in the scene), under the plate's markings, with a dashed outline. Back of the bed is the top of the texture; the first row of `probed_matrix` is the front.
- **The plate is lit far brighter than its texture** (measured with the case off from above: a texture grey of 40 shows as 174, 0 as about 150, 230 as 251), so `underLight` maps each colour into what can show (`LIT` is the measured table, `SHOWS` the range) and back. If the twin's lighting changes, measure again (grey patches in `plateArt`,
  a screenshot, the pixel values) and change `LIT`. The twin's tints are paler than the map's; the mesh is only visible with the case see-through or off.

## The Slicer's plate on the bed ("Show on the printer", 14 December 2026)

- The Slicer's toolbar button **Show on the printer** (Check group, `showOnPrinter` in `slicer-prepare.js`) sends the plate's visible objects as a `dv-slicer-plate` event: each object's triangles where it stands (`SlicerModel.worldShape(o).positions`, printer millimetres, the frame the G-code uses) and its head's colour. `workshop.js` hands it to `showSlicerPlate` (`workshop-part2.js`), which keeps it in `twin.slicerPlate` (so a twin built later gets it) and calls `twin.model.setSlicerPlate(list)`.
- `setSlicerPlate` (`twin3d-part2.js`) builds one mesh per object (at most `MAX_PLATE_TRIANGLES` 400,000 in all, every nth triangle dropped past that) in `shared.slicerMeshes`; `liveScene` draws them on the bed (`planned`) **only while nothing prints or pauses** and then draws no finished print. `slicerPlateShown()` says how many.
- The first time it arrives with the case closed, the twin's own See-through button is pressed (taking the plate off closes the case again) and the Top view is chosen, because from the front the gantry hides the bed. The quiet line says "The Slicer's plate, not sliced yet: N objects where they will print." (`plateWords` in `workshop-part1.js`, whole sentences per case; during a print it says the plate shows again after it); `#twin-plate-off` takes it off and hides the "Press the printer" hint while it shows (`html.slicer-plate-on`). Nothing is sent to the printer.
- Checks: `tests/test_plate_twin_browser.py` (source, everywhere) and `node tools/plate-twin-check.js` (1366 and 390 px, a pixel comparison with the plate on and off).
