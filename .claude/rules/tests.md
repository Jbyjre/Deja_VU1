---
paths:
  - "tests/**"
---

# Test notes

- Error codes: `tests/test_error_codes.py` (the table, the reader, `wiki_page`, `printer_problems`, `translate_state`, a stand-in printer over the wire),
  `tests/test_printer_problem_feed.py` (live feed, logbook, rules, Tester mode), `tests/test_error_guides.py` (the fetcher with a canned wiki, the routes, the tester
  report) and `tests/test_error_assistant.py`. No test asks the internet.
- The Slicer: `tests/test_engine_installer.py` (a stand-in release server and engine from `tools/stand-in-engine.py --make-engine`: download, checksum, unpack, check, update, cancel, bad archive), `tests/test_slicer_working.py`, `tests/test_slicer_model.py` (runs `tests/slicer_model_check.js`, the plate model with cutting and splitting, `tests/slicer_cut_check.js`, the cutting geometry, and `tests/slicer_paint_check.js`, painting and plates spread over several plates, in Node), `tests/test_slicer_paint_browser.py` (`node tools/slicer-paint-check.js`: painting, support painting, a painted model saved and sliced, several plates saved and opened again, at 1366 and 390 px; skipped without Node, Playwright and Chromium), `tests/test_slicer_gcode.py` (the Preview's G-code reader in Node: `tests/slicer_gcode_check.js`) and `tests/test_slicer_browser.py` (runs `node tools/slicer-check.js`: 140 browser checks with a stand-in engine, 11 of them on filament by object and the view from underneath, 2 on the Preview at 390 px, 14 of them on pins for cut parts, dragging the cut plane and settings kept with a saved project, 22 of them on the camera and keys, 6 on the filament picker, 4 on saved settings and 9 on the estimated cost, the history time, the bed range and Print on another U1; skipped without Node, Playwright and Chromium). `tests/test_calibration.py` (calibration prints and the printer-setting allowlist), `tests/test_calibration_browser.py` (`node tools/calibration-check.js`, 20 checks), `tests/test_slicer_sequence.py` (`tests/slicer_sequence_check.js`, geometry of printing one object at a time, in Node) and `tests/test_order_browser.py` (`node tools/order-check.js`, 31 checks); the two browser ones skip without Node, Playwright and Chromium. No test runs the real engine; `python3 tools/engine-selftest.py` does (9 of 9 on 22 November 2026, Linux), and so can a person on their own computer.
- Parts and the Slicer plan (CREATE): `tests/test_part_check.py` (size, volume, weight and the closed-shell check on hand-built shapes: a cube, a cube with a face missing, a flipped face, two pieces, the triangle limit), `tests/test_part_versions.py` (versions recorded by every
  assistant tool that saves a model, going back to an earlier one, a file edited or deleted since, library models of each kind starting a part, and the plan's rules: step names, copies, settings limits, `send` after a slice, nothing after `send`, 24 steps at most, and a scripted model sending a plan through the real chat loop),
  `tests/test_parts_api.py` (the routes over HTTP) and `tests/test_parts_browser.py` / `tests/test_plan_browser.py` (run `node tools/parts-check.js`, 53 checks, and `node tools/plan-check.js`, 35 checks; skipped without Node, Playwright and Chromium).
  `tests/test_plan_browser.py` also holds `TestEveryQueueButtonSendsTheKeyTheServerReads`, a source test that runs everywhere. Both browser tools seed their own data folder with Python and a stand-in local AI; the plan check slows the stand-in engine (`STAND_IN_DELAY`)
  so Stop has a running slice to cancel. Nothing there ran a real AI choosing the tools, the real engine on a plan, or a real U1.
- Bed mesh care (CARE.2): `tests/test_mesh_history.py` (the arithmetic on hand-made meshes: tilt, bowl, twist and a single bump found where they are, the comparison, the advice and its sources, keeping, forgetting and the limit of 30), `tests/test_mesh_measure.py` (the job on practice printers
  with a stepped clock: heat, settle, probe, Stop before and after the probe begins, a refusal in the printer's words, one at a time, the older Probe and Load buttons waiting; over HTTP; and against `tests/fake_moonraker.py`, whose `BED_MESH_CALIBRATE` now makes a 5 by 5 mesh),
  `tests/test_mesh_care_source.py` (the page's pieces as source, runs everywhere) and `tests/test_mesh_browser.py` (runs `node tools/mesh-check.js` on demo data at 1366 light, 1366 dark and 390 px, with a pixel check of the twin's colours; skipped without Node, Playwright and Chromium).
  Nothing there ran on a real U1.
- Head care (CARE.1): `tests/test_head_wear.py` (counters read as `None` when unreported, hours per head, the two Snapmaker tasks and their reason sentences, an owner's own limit, the printer's message, `across`, which heads a file names, over HTTP, and a stand-in real printer), `tests/test_head_care_source.py` (the
  page's pieces as source, runs everywhere) and `tests/test_heads_browser.py` (runs `node tools/heads-check.js` on three practice printers in light, dark and at phone width, then the Farm desk; skipped without Node, Playwright and Chromium). Nothing there ran on a real U1.
  **When you wait on a background job written as `( cmd; echo exit=$? >> log ) &`, a "completed" notice only means the wrapper returned; the real finish is the `exit=` line, and a reused log can still hold an old one: check the log was rewritten first.**
- Calibration helpers (CARE.3): `tests/test_calibrate_read.py` (the parsers on the lines a U1 prints and on hostile ones, `settings_facts`, a figure the printer does not report staying `None`, the offset comparison), `tests/test_calibrate_records.py` (keeping, the limits, demo and real apart,
  forgetting, a damaged file), `tests/test_calibrate_jobs.py` (the runs on practice printers with the wait set to 0, the refusals in words, one run at a time, every other control refused while a run lasts but Halt and the restart, a print start refused, over HTTP, and against
  `tests/fake_moonraker.py` which stores the G-code it was sent and prints a tuning and a shaper fit), `tests/test_calibrate_care_source.py` (the page's pieces as source, runs everywhere) and `tests/test_calibrate_browser.py` (runs `node tools/calibrate-check.js`, 92 checks on practice printers
  at 1366 light, 1366 dark and 390 px; skipped without Node, Playwright and Chromium). Nothing there ran on a real U1.
- Safe controls (CARE.5): `tests/test_control_safety.py` (the bed table against Snapmaker's guide row by row, the advice for one, several, clashing and unknown materials and another plate, the nozzle floor and the Z offset, heater limits, what a print locks and why, every control route classified, one motion at a time with two presses at once, practice printers over HTTP and a stand-in real printer with its own limits),
  `tests/test_safe_controls_source.py` (the page's pieces as source, runs everywhere) and `tests/test_safe_controls_browser.py` (runs `node tools/safe-controls-check.js` at 1366 light, 1366 dark and 390 px; skipped without Node, Playwright and Chromium). `tests/test_calibrate_jobs.py` also holds `ReadingTheReplies` (a run reading replies that trail the command). Nothing there ran on a real U1.
- Printer announcements (CARE.6): `tests/test_printer_announcements.py` (the parsers on Moonraker's documented examples and on hostile or broken input, a real client against `tests/fake_moonraker.py` for each notification, the update status read on connect and a printer without an update manager, nonsense leaving the link up, the list keeping problems next to a long feed,
  watch-only, `GET /api/printer/problems` over HTTP, the `printer_notice` event published once, the page's pieces as source) and `tests/test_announce_browser.py` (runs `node tools/announce-check.js`, 43 checks at 1366 light, 1366 dark and 390 px with the route answered by the check; skipped without Node, Playwright and Chromium). Nothing there ran on a real U1.
- Head swap (COLOUR.2): `tests/test_head_map.py` (35 tests: the pure rules for a table, a swap and a reset, the practice printers, a real client against `tests/fake_moonraker.py` (which refuses `SET_PRINT_EXTRUDER_MAP` while printing and gives the table back at the end of a print), the route over HTTP, the swaps the gate offers and the whole gate on a practice printer), `tests/test_head_swap_source.py` (the page's pieces as source, runs everywhere) and `tests/test_head_swap_browser.py` (runs `node tools/head-swap-check.js` at 1366 light, 1366 dark and 390 px and a full flow, with `--shots <folder>` for pictures; skipped without Node, Playwright and Chromium). Nothing there ran on a real U1.
- Big print files for the twin (TWIN.2): `tests/test_preview_big.py` (26 tests: `Kept` and its layer thinning, the line splitter on pieces, a file read in pieces equal to the whole text for every sample and a two-colour file in three piece sizes, the bounded read's working room, the background job against `tests/test_real_printer.py`'s stand-in printer with a gated stream (progress, a newer file stops the old job, a failed read, a dropped connection, the ceiling, no size, the route over HTTP, no job for a small file, the cache) and the page asking again as source). Patches `MAX_WALL_POINTS`, `WORK_FACTOR`, `MAX_LAYER_STEP` and the other limits at run time, so read them at call time. Nothing ran on a real U1.
- AI settings (AI.3): `tests/test_ai_settings.py` (23 tests, the scripted model from `test_ai_assistant`, a second stand-in connection made with `ai_assistant.test("codex")`) and `tests/test_ai_settings_browser.py` (runs `node tools/ai-settings-check.js`, 27 checks; skipped without Node, Playwright and Chromium).
- More colours than heads (COLOUR.6): `tests/test_colour_split.py` (28 tests; builders `project`, `banded` and `layered_gcode` make painted six-colour projects and sliced files; `TestASliceAddsThePauses` slices through the stand-in engine with a four-head profile) and `tests/test_colour_split_browser.py` (`node tools/colour-split-check.js`, the Files section at 1366 px light, 390 px and 1366 px dark; skipped without Node, Playwright and Chromium).
- Colours by height (COLOUR.3): `tests/test_colour_runs.py` (12 tests: one colour, colours by height, mixed layers, the prime tower left out, pause commands with the layer before them, the first tool counted as already selected, the words, the route over HTTP), `tests/test_twin_layers.py` (the slider's colour words and tick marks) and `tests/test_print_preview.py`.
- Material bonding (COLOUR.5): `tests/test_material_bond.py` (11 tests: the matrix against the rows of Snapmaker's page, symmetry, 16 strong and 12 bondable pairs, the family names, the sentences, and the gate's use of the heads that will print).
- Firmware commands (SLICER.9): `tests/test_firmware_commands.py` (29 tests: the analysis counting each command word with its first line and cutting comments, reading the printer's table, the comparison and its words (one or several missing commands, a missing pause, a long list, no list, an error state, a practice printer, hostile rows), the gate on a practice printer, and a real client against `tests/fake_moonraker.py` whose `gcode` status object holds the table). No test asks a real U1 which commands it lists.
- The colour checker: `tests/test_colour_firmware.py` and `tests/test_colour_wifi.py` run the real `hardware/colour-checker/code.py` against
  `tools/colour_pico_sim.py` (stand-in `board`, `busio`, `wifi`, `socketpool`, a model of the AS7341; the Wi-Fi tests use real sockets to the real
  server and one shared simulated clock), `tests/test_sensor_settings.py` and `tests/test_sensor_wifi.py` (the server side), `tests/test_colour_holder.py`
  (the STL parts: closed meshes, the light path, no wall under 0.8 mm), `tests/test_colour_bench.py` (recording, the sums, the rules against overclaiming),
  `tests/test_colour_checker_files.py` and `tests/test_colour_setup_browser.py` (runs `node tools/colour-setup-check.js`: the setup window, a fake USB port,
  Confirm Print and the bench, then `--only entry` in a browser session of its own: the four places that offer the setup, with the module off, and a close and reopen in one go; skipped without Node, Playwright and Chromium). `tests/test_colour_plan_browser.py` runs `node tools/colour-plan-check.js` (the Files colours panel: what sharing a head costs, at 1366 and 390 px). Three more skip where their tool is missing: `tests/test_colour_lan.py` (no network address besides
  loopback), `tests/test_colour_micropython.py` (no `micropython` program; `sudo apt install micropython`, 1.22.1 was used) and `tests/test_colour_library_contract.py` (set
  `DEJAVU_AS7341_SOURCE` to `adafruit_as7341.py`; `pip download adafruit-circuitpython-as7341 --no-deps --no-binary :all:`). Nothing there ran on a real Pico W.
- Privacy: `tests/test_privacy.py` (the list against the code: modules that open a connection, web addresses in the backend and scripts, no CDN, Tester mode's modules cannot reach out, `docs/privacy.md` equals what `tools/privacy_doc.py` makes, the README and Settings
  carry it) and `tests/test_privacy_browser.py` (runs `node tools/privacy-check.js`; skipped without Node, Playwright and Chromium).
- Files' Projects part: `tests/test_project_index.py` (what a file says about itself for each source, the sliced time and weight, the list, the permission, Open and the conversion of each
  source's sample project, changed projects keeping the earlier copy, the slicer hand-off with a stand-in `Popen`), `tests/test_project_index_api.py` (the routes over HTTP: module switches,
  this-computer rules, no path from the browser) and `tests/test_projects_browser.py` (runs `node tools/projects-check.js`: the question, the list, search, sort, Open onto the Slicer's plate,
  a changed project, the grid view, contrast in light and dark, 1366 and 390 px; skipped without Node, Playwright and Chromium). The sample builders stamp the current second into a zip, so
  two builds of one sample differ by a byte: build it once.
- Files' On the printer part (FILES.4): `tests/test_printer_files.py` (the helpers: paths, rows, rename pairs, picture choice; the routes over HTTP against `tests/fake_moonraker.py`: listing, a rename that a taken
  name cannot spoil, the running file refused with no request to the printer, a batch delete that keeps going, the 403 "in use" worded without blaming the key, watch-only, module off, hostile paths, pictures served,
  cached and empty, a download with Range) and `tests/test_printer_files_browser.py` (runs `node tools/printer-files-check.js`: the list, pictures, search, sort and grid remembered, the bar, rename, delete,
  Print into Confirm Print, Download, the running file held, 390 px, dark, no printer and a practice printer; skipped without Node, Playwright and Chromium). The stand-in answers DELETE and move like Moonraker's file
  manager (a move replaces, the running file is 403) and `tests/fake_moonraker_serve.py` takes `add_file` and `drop_file`. Not run on a real U1.
- Standard-library `unittest`. API tests start the real server on a spare port. Tests use
  simulated printers, temporary folders and `tests/fake_moonraker.py` (a Moonraker stand-in built
  from Moonraker's source); none contacts a physical printer.
- The tests run in a temporary data folder (`storage.DATA_DIR`, set when the runner imports
  `storage`), never the real `backend/data/`. `test_tests_never_touch_the_real_data_folder` checks
  every module.
- Run the module you changed while working (`python3 -m unittest tests.test_api`), the full suite
  once before pushing (`python3 -m unittest discover tests`, about 15 minutes). Don't run an app or
  demo server while the full suite runs; one run failed an automation test that passed on its own.
- Count the tests with
  `python3 -c "import unittest; print(unittest.defaultTestLoader.discover('tests').countTestCases())"`.
  Quote a count and date only from a run you made, and change every copy together (README,
  `tools/readme-images/boards.html`, `docs/slicer-workspace-validation.md`, `docs/testing.md`).
- Some tests read source files as text (`test_frontend_refresh.py` reads the arcade, through
  `tests/frontend_parts.py`, which joins a split file's parts so a test finds code in whichever part holds it;
  `test_install_blocks.py` reads the README). Write such
  tests so spacing doesn't matter.
- `test_ai_assistant.py` holds the shared helpers (`Base`, `act`, the fake servers) and the first half of the AI tests;
  `test_ai_assistant_more.py` the rest, importing those helpers.
- The twin tests (`test_twin_fx`, `test_twin_sync`, `test_twin_homing`) run `twin3d-part1.js` and `twin3d.js` together in
  Node, in that order, as the page does.
- Tests that finish prints must reset the print queue (bed clearance). Tests that start the launcher
  set `DEJAVU_NO_REGISTER=1`.
- Don't `pkill -f 'backend/app.py'` from a shell whose own command line contains that text: it
  kills the shell. Kill by PID; stop and restart a server in two separate commands.
- Tester mode: `tests/test_tester.py` (the optional-switch build: it sets `modules.TESTER_ALWAYS_ON = False`; masking, thinning of a
  26 MB week, the zip, the demo sample, the guide's names), `tests/test_tester_study.py` (the always-on build, the 22 questions, answers,
  the study routes, the move from the 52-question file), `tests/test_tester_insights.py` (the wider record, how people pressed, paths,
  the first run, error kinds, the findings, `TestFixFirst`: stalls, the lost server, the ten, the whole engine output, nothing private
  in any file), `tests/test_tester_reports_tool.py` (`tools/tester-reports.py`, schemas 1 to 3, the combined fix-first list),
  `tests/test_tester_printer.py` and `tests/test_tester_browser.py`, which runs `node tools/tester-walk.js` (a run kept off with
  `DEJAVU_TESTER=0`, then the shipped build: setup with no pop-up, a print, mistakes on purpose, a tagged note, the questions opened from
  Settings, the download) and reads the zip. `node tools/tester-walk.js --overhead --same-server` measures what recording costs on the
  Printer page.
- Page bugs from a tester's report: `tests/test_testfix_browser.py` runs `node tools/testfix-check.js` (gauge, time-lapse list, Keep a
  copy, the AI shortcut's width, the camera fallback, a lost server, six copies at once, an idle printer's freezes; each fails on the
  code before the fix). `tests/test_long_jobs.py` covers the server side (a copy is a job, a video streams and answers Range) with
  `tests/fake_moonraker.py`'s throttled videos; `tests/fake_moonraker_serve.py` runs that stand-in as its own process for the browser
  checks. These browser checks block the service worker and mark setup as seen, and the Chromium here draws WebGL in software.
- Translations: `tests/test_i18n.py` (the scanner, the catalogue files, the checks on a translation, `tools/i18n.py`'s commands in a temporary folder;
  no browser) and `tests/test_i18n_browser.py`, which runs `node tools/i18n-check.js` (32 loader scenarios, then every screen and every part of it in English
  and in the pseudo language; skipped without Node, Playwright and Chromium). Spanish is installed (23 November 2026, made by an AI, no native speaker has read it): `TestSpanishIsInstalled` and `TestSentencesStayWhole` in `tests/test_i18n.py` check it as files and the server's sentences as source; `tools/setup-walk.js` (`tests/test_setup_walk.py`) checks the first-run Language step in Chromium.
- Panes (SHELL.1 and SHELL.7): `tests/test_panes_browser.py` runs `node tools/panes-check.js` (the docked side panes of All printers, Files › Projects and AI, folding, resizing and Reset layout, the floating G-code console and Objects list, pinned and put back, the Projects preview keeping its picture's shape, 1366 and 390 px; skipped without Node, Playwright and Chromium). `tests/test_plate_project.py` `KeptSettings` covers `DejaVu/settings.json`.
- Text and glass: `tests/test_text_system.py` checks glass.css, text.css and text.js as source (the two grades, the accessibility fallbacks, the room's framing values, the
  file-name splitter run in Node) and runs `node tools/text-audit.js --widths 1366,390` in Chromium: every screen with very long names, nothing may be clipped, outside its
  box, hidden by a box or pushed out of the window, stacked one character a line, flush against its panel's edge, touching or overlapping another panel, colliding, wrapping a compact control, unreadable when cut or under 11 px, text that falls under 4.5 to 1 against what is behind it (`contrast`: a 1x1 canvas turns every colour into red, green and blue, translucent layers are laid over the opaque one beneath; text over a picture or gradient, disabled controls and nearly clear text are left out; it found the Slicer's white-on-blue buttons and the plate drawing's dark numbers in dark), and every control needs 24 px and a name. `--focus` adds a Tab walk (every stop must show a
  focus ring and not be hidden); run it by hand after changing a screen. A finding is fixed in text.css or the screen's own CSS, never by loosening the audit. `--lang pseudo` (or an installed language) runs the same audit with longer words.
- GitHub Actions runs the suite on Python 3.8, 3.10, 3.12 and 3.13 (Ubuntu 24.04). Write no
  parenthesised `with (a, b):`; `ruff check --select E701,E702 backend tests tools` must stay clean.
- **Before every push: `python3 tools/preflight.py`** (stdlib only, under a minute): every tracked `.py` file parses with Python 3.8's grammar, `compileall`
  (what CI runs first), ruff E701/E702 when ruff is installed, `wrangler.jsonc` keeps its `previews` block and `assets.directory`, `VERSION` matches `frontend/versions.json`.
  Then the whole suite once for any change to tests, screens or stylesheets. **After the push: `python3 tools/preflight.py --after-push`** lists the check runs
  for HEAD (Python 3.8, 3.10, 3.12, 3.13 and Cloudflare's "Workers Builds") and exits 1 on a red one. A test that pins a list (the last ten stylesheets in
  `test_dark_theme.py` and `test_pagebar.py`, load orders) changes in the same commit as the list: 9 December 2026 two new stylesheets went into the page and
  those two tests, found only by the full suite, would have turned every Python job red. Browser tests skip in CI (Node but no Playwright), so a browser tool's own
  run is the only proof of it: run its test file before the push.
- Security: `tests/test_security.py` (the real server: the three access choices, the activity list, headers on every page and their hashes, refused requests, hostile names, limits, a flood of connections,
  zip and XML bombs, planted secrets in answers and backups, the plugin pane's own policy, no inline handler or `eval` in the page's files; it runs `tools/security-audit.py` in a clean process),
  `tests/test_security_browser.py` (`node tools/csp-check.js`: every place and part at 1366 and 390 px under the enforced policy, a plugin pane, two probes) and
  `tests/test_security_card_browser.py` (`node tools/security-check.js`: the card, light and dark, a real mouse press that must not move the screen). Browser tests skip without Node, Playwright and Chromium.
  A request with a network-address Host label stands in for another device; the test client itself connects from loopback, so the activity list shows `127.0.0.1` there.
  `tests/test_security_printer.py`: the G-code settings scan (`gcode_tools.FIRMWARE_SETTING`), the Console refusing them from another device, the command limit (**`rate_limit` is off under the runner unless a test
  sets `DEJAVU_RATE_LIMIT=1`; it clears with `rate_limit.reset()`**) and Forget all keys (plants a key of each kind, presses it over HTTP and searches every file in the data folder, hidden `.prev` copies included).
  `tests/test_app_updates.py` also checks `update-origin.json` and `origin()`.
  `tests/test_security_keys.py` (13 December 2026) plants every kind of key (`PlantedKeys` in `test_security_printer.py`), asks every GET route, types keys into forms, pastes them into a tester note and then searches every data file (only `HOLDERS` may hold one), the tester zip, a backup, the launcher window (`console.write` patched) and every answer; it pops `DEJAVU_TESTER` so Tester mode records.
  `tests/test_security_limits.py`: 15 hostile print files through `gcode_tools.analyze`, `print_preview.build`, the metadata and picture readers (valid JSON with `allow_nan=False`, under 20 s, bounded), and the assistant's tools through `ai_assistant._carry_out` with outside paths (a canary file in a temporary folder must stay unread and untouched), smuggled second commands and out-of-range values.
- Cockpit: `tests/test_link_latency.py` (the delay from pongs and quick questions, `retry_now`, `POST /api/printers/retry`; real WebSocket frames fed to the real reader), `tests/test_linkorb_browser.py` (`node tools/linkorb-check.js`: the
  orb against the Moonraker stand-in as its own process), `tests/test_console_log.py` (the Console's motion refusal, the log shapes the page reads, the 80-line route) and `tests/test_console_browser.py` (`node tools/console-check.js`:
  the console and the macro buttons on demo data, the log fed by answering one route). Browser tests skip without Node, Playwright and Chromium.
- The twin's quiet line and its cards: `tests/test_twin_sure.py` (the words for each state, ages and clocks, the Feed button starting nothing by itself, in Node), `tests/test_twin_touch.py` (`view` and `plan` for
  every part in Node, units, limits, refusals, every route and field against `_CONTROL_ACTIONS`, load order, pick ids, escaping) and `tests/test_twin_touch_browser.py` (`node tools/twin-touch-check.js`: real presses
  on demo data at 1366 light, 1366 dark and 390 px, at least 80 passing lines; skipped without Node, Playwright and Chromium).
- The layer slider: `tests/test_twin_layers.py` (`TwinLayers.read` and `viewFor` in Node: the words for following, looking at an earlier layer, not started and nothing to slide; the markup, load order,
  the twin's three calls) and `tests/test_twin_layers_browser.py` (`node tools/twin-layers-check.js`: drag, arrow keys, the end of the slider, Back to live, inside the window; light, dark, 390 px; and a file with supports
  and a prime tower, proven by wrapping the drawing calls and counting what each frame draws; at least 35 passing lines; skipped without Node, Playwright and Chromium). `tests/test_print_preview.py` checks the kinds of extrusion.
- The printers wall: `tests/test_farm_cams.py` (`FarmCams.every`, `pick`, `say`, `failure` and `layoutFor` in Node, the markup's name and escaping, the load order, the demo's drawing) and `tests/test_farm_cams_browser.py`
  (`node tools/farm-cams-check.js`: pictures, the heads' spools, the pace, none while hidden, a press opens the printer, Cards, Wall and Live pictures remembered, a failing picture dimmed with its reason; 1366 light, 1366 dark and
  390 px; skipped without Node, Playwright and Chromium). `tests/test_fleet.py` also checks the heads' spool fields in the fleet row.
- SHELL.8 polish: `tests/test_shell8_browser.py` (source tests that always run: the Slicer's main buttons use `--on-accent`, the plate drawing's numbers and dark rules, the offer being one orb message with no dock row, the Automations grid, the Photo studio's empty preview; and `node tools/shell8-check.js`, 34 checks at 1366 and 390 px in light and dark on demo data: the offer with its Open here button, the Automations builder fitting a screen and saving a rule, the Photo studio's empty preview, the connection orb's Connection settings button, contrast of the Slicer's main buttons and the plate drawing's numbers; skipped without Node, Playwright and Chromium).
- Every button: `node tools/button-sweep.js` (by hand, about 20 minutes; `--width 390`, `--place <id>`) presses each visible button,
  role=button and in-page link on every sidebar place with demo data and lists those that changed nothing (parts that redraw on their
  own are measured first and left out). Not in the suite because of its length; run it after adding or rewiring buttons. A listed
  button is a lead to read, not a verdict. Buttons whose words end, delete or restart something are not pressed.
- Settings and typing: `node tools/settings-check.js` (by hand, about 15 minutes; `--width 390`, `--view a,b`, `--only stick|edits`, `--list`)
  changes every switch, choice, slider and field on every view (each part of Settings, the Printer and Files is a view) with demo
  data, keeps the ones that write to the browser's storage or send a change to the server, reloads and reads them back; then types
  into every field, leaves the screen refreshing and checks the words and the focus stayed. It leaves demo data, the language and
  who may use the app alone, and puts every change back. It shares `tools/sweep-kit.js` with the button sweep.
  `tests/test_flow_settings.py` runs it on three views (skipped without Node, Playwright and Chromium) and checks the catalogue
  texts and fixes it led to as source.
