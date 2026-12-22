---
paths:
  - "backend/**"
---

# Backend notes

Standard-library Python only, written for 3.8 or newer (GitHub Actions runs 3.8, 3.10, 3.12 and
3.13). Runtime data lives in `backend/data/` (gitignored) or `DEJAVU_DATA_DIR`. Real-printer,
slicing and launcher files have their own notes in this folder.

## The server (`app.py`)

- `_dispatch` picks the printer (`?printer=<id>`, else the default), runs the handler inside
  `mock_moonraker.selection_only(id)` and maps exceptions to 400/404/409/502/500.
- GET routes: `_DATA_ROUTES` (printer figures: module-gated, then connected-or-`?demo=1`) and
  `_APP_ROUTES` (the dashboard's own settings: module-gated only). Write actions: `_CONTROL_ACTIONS`
  and `_QUEUE_ACTIONS`; other POSTs are an if-chain in `_handle_api_post`, some matched piece by
  piece (`parts[...]`, `verb ==`).
- A module-owned GET outside the tables must also be added to `module_routes()`, or the browser
  keeps calling it while the module is off.
- `_tag()` mutates what a `_DATA_ROUTES` producer returns, so return a fresh dict each call.
- `/api/app/alive` is answered in `do_GET` before dispatch and does no slow work. Never do network
  or subprocess work while holding `app_updates._lock`.
- Never write to `sys.stdout` or `sys.stderr` in request code: under `pythonw.exe` there are no
  streams and a log line broke every POST reply. Use `console.write`.
- `app._bind()` retries a busy port, then exits `PORT_IN_USE` (3). `_listen()` opens one socket for IPv6
  and IPv4 (`DualStackServer`, `::` with `IPV6_V6ONLY` 0) and falls back to `0.0.0.0` where IPv6 is
  missing (`DEJAVU_IPV4_ONLY=1` forces it); a busy port is never hidden by the fallback. An IPv4 caller
  then shows as `::ffff:a.b.c.d`, so `_this_computer` unmaps it before judging loopback.
- The handler speaks HTTP/1.1 so a browser keeps one connection for many files. Keep-alive is opt-in
  per reply (`end_headers`): only a GET or HEAD with a Content-Length, or a 204/304, keeps it; streams
  (`_no_keep_alive()`), the WebSocket and every POST send `Connection: close`. A new reply without a
  length closes by itself, so a forgotten header can never leave a browser waiting. `disable_nagle_algorithm`
  is on: without it each file on a kept-open connection waited about 40 ms (measured 24 November 2026).
- `static_files.send()` answers the page's text files (js, css, html, json, svg and the like, 1 KB and
  up) gzip-compressed, cached in memory by mtime and size, with an ETag and a 304. Pictures, fonts,
  small files and Range requests go to the built-in file server, and so does every request from this
  computer (`same_computer`: no network to save, only time). `tools/load-time.js` measures start-up and
  page load (this computer, phone-like Wi-Fi over the network address, second visit).
- The live feed ticks every 250 ms while a page is open and every 2 s while none is (`live_feed._pace`,
  `QUIET_TICK_SECONDS`); the tick count stays in quarter seconds so "every Nth tick" checks keep their meaning.
- `refind.watch` (the wider network search for a printer that moved) runs only while a page is open
  (`idle_stop.pages_open()`); `check()` itself is unchanged.
- The live WebSocket sends `{"type":"alive"}` with its 20-second ping; the page reconnects a link that
  has heard nothing for 50 s (`watchLive` in `workshop-part5.js`), since a browser can't see pings.

## One printer interface (`mock_moonraker.py`)

- The single interface for simulated and real printers. Real printers delegate to
  `moonraker_client.MoonrakerPrinter`. Every new printer function needs both paths.
- Demo and sandbox hooks start with `_sim()`, which refuses real printers. Demo data never reaches a
  real printer.
- The selected printer is thread-local. A worker thread answers for the default printer unless it
  wraps itself in `mock_moonraker.use_printer(pid)`.
- `machines.py`: printer profiles. `machines.U1` is the reference and default; any other Klipper
  printer is `from_klipper()`, built only from what it reports. An unreported size disables the
  bounds check with a warning, never a guess.
- Demo printers show as "Demo printer 1/2/3" (ids `u1-workshop`/`u1-studio`/`u1-garage`, kept so
  saved records match). Demo printer 1 prints `two_benchies_two_colours.gcode`.

## Modules and switches (`modules.py`)

- Each module has a `kind`: `extra` (Settings → Optional extras lists only these eight: auto_print,
  webrtc_camera, led_status, wled_bridge, home_assistant_bridge, color_check, ai_assistant, screen_video), `setting` (camera,
  timelapse, handoff, tester: a switch in their own card) and `core` (always on, no switch on screen).
  A new feature that needs something outside Deja Vu1 is an `extra`; anything else is `core`.
- The server enforces every switch (a disabled module's routes answer 403; tests switch core ones
  off). `modules.is_enabled()` returns True for unknown ids, so a typo in a route's module id
  silently ungates it.
- `_defaults` in modules.json versions one-time switch-ons; version 3 switched every `core` module
  back on once.
- `modules.DEFAULTS_ON` (filament_inventory, sanity_check, compare, auto_print) start on.

## Storage and safety copies

- `file_library.clean_name` keeps file names plain: accents come off (Käse is Kase), letters of other alphabets
  become a short code from the whole name (`model-3f9a1c.stl`) so two names never collapse into one file. A
  cleaned name cleans to itself; keep it that way, because every lookup runs through it.
- **Library folders (FILES.1, 12 December 2026).** A folder is a name on a file, never a directory: files stay flat in `files/`, so names and every route that takes a file name are unchanged. `file_folders.json` (`_FOLDERS_PATH`, written with `storage.save_json`, so a damaged file is repaired from its last good copy) holds the folder names, which lets an empty folder exist; the folder of a file is in the library index. `folders()`, `create_folder`, `rename_folder`, `delete_folder` (files stay, unfiled), `set_folder` and `move_files` (all or none, at most 500) do the work; a name is at most 40 characters (`MAX_FOLDER_NAME`), at most 100 folders (`MAX_FOLDERS`), compared without case, and an empty or taken name is a `ValueError` the route answers as 400 in words. Routes in the `/api/files/` block of `app_post.py`: `folder/create {name}`, `folder/rename {name, to}`, `folder/delete {name}`, `folder/move {names, folder}` (an empty folder unfiles); `GET /api/files` returns `folders` beside `files` and `recent`. `reset()` removes the folders file. The online demo simulates all four (`tourFolders` in `frontend/app-demo.js`, `tour.sim.folders`).
- `storage.save_json` writes atomically and keeps a hidden `.<name>.prev`; damaged files are
  repaired from it or a safety copy. Code that lists a data folder must skip names starting with ".".
- A module that keeps files sets `_DATA_DIR = storage.DATA_DIR`
  (`test_tests_never_touch_the_real_data_folder` checks every module).
- `memory.py`: safety copies in `<data>/snapshots/` every 6 h, at start-up and before updates;
  restore with undo. `backup.py`: versioned full app-data ZIP with checksums, credentials omitted;
  recovery validates first and writes a separate data folder, never the running one.
  Recovery switches off automatic modules and queue advancement, remaps internal paths and resets
  engine readiness.

## Checks before a print

- `print_gate.py` is Confirm Print; the server checks again at start. `health(..., blocking)` holds
  the score at `BLOCKED_CEILING` (54) with band `"blocked"` while anything blocks. Never let a score
  read good beside a refused start.
- `gcode_tools.py`: pre-flight against the machine's volume (U1 270 × 270 × 270 mm). Colours from
  files are validated (`_HEX_COLOUR`) because they end up in style attributes.
- Spool weights: `grams_remaining` may be None (unknown, never 0); `weight_source`
  weighed|estimated|unknown. `live_feed` records the head-to-spool map at a real print's start
  (`<data>/print_spools.json`) and `deduct_after_print` charges that roll; `move_charge` corrects it.
- Bed clearance: `print_queue` keeps `bed` per printer (clear | awaiting_clear | in_use);
  `start_next` holds while awaiting; `confirm_bed_clear(job_key)` must name the print that ended
  last. Tests that finish prints must reset the queue.
- Inventory starts empty; multi-tool use without measured per-head totals is not deducted from a
  guessed spool.

## Time left (`print_eta.py`)

- One estimate of how long a print has left, for every screen, rule and sensor: `mock_moonraker.get_printer_state()` attaches `state["eta"]` to a printing or paused
  printer (`remaining_hours`, `total_hours`, `basis`: `file` / `file_and_pace` / `pace`, `weighted_by`: `bytes` / `slicer` / `file`, `slicer_hours`, `pace`, `settled`,
  `words`); `fleet.summary_for` reads it into the row's `remaining_hours`, automations (`_hours_left`) and the Home Assistant sensor read it too. `None` when there is
  nothing honest to say (no file estimate and under 2 % or 2 minutes of print).
- The method: start from the file's own estimate (Moonraker's `estimated_time`, `job["total_hours"]`), measure this print's pace against it (`print_stats.print_duration`
  is Klipper's time from the first extrusion, without pauses), and let the pace count for more as the print goes (`PRIOR` 0.15, the weight is `q / (q + PRIOR)`, the pace
  limited to 0.25 to 4 times the file's), so near the end it is all pace. `q` is the share of time done: the slicer's own M73 progress where it differs from the bytes
  (`display_status.progress`, subscribed only where the printer lists that object), else where the byte the printer has read up to falls on the file's byte-to-time
  track (`print_eta.remember` takes it from `print_preview` whenever the twin loads a real printer's file; the track is used only when the file's size matches to 1 %),
  else the bytes. The old formula (elapsed / progress - elapsed) read 16 h early in a 7 h multi-colour print because colour changes spend time and read little file.
- Not verified on a real U1: whether its firmware lists `display_status` or sends M73 lines, and how close the estimate runs on long multi-colour prints. The tests use
  stand-in numbers (`tests/test_print_eta.py`).

## Everything else, briefly

- `maintenance.py`: 7 tasks; `snooze()` 1, 3 or 7 days; `record_swap(..., nozzle=)` also writes
  `tool_setup`. `logbook.py`: per-printer problems and fixes; demo entries never mix.
- `automations.py`: triggers include progress, time_left, layer, error, link_lost; actions include
  cool_down (never mid-print) and macro (must be one the printer lists). `notifications.py` sends
  only from rules.
- `home_assistant_bridge.py` (28 sensors), `wled_bridge.py`, `modules.py` (34 module ids).
- `pairing.py`: device keys (hash stored, HttpOnly cookie); redeeming again from a paired browser
  replaces its entry. The optional device lock (`_locked_out`) always allows loopback.
- `qr.py`: standard-library QR codes, checked against python-qrcode. `phone_link()` in app.py.
- **Privacy list (29 November 2026): `frontend/privacy.json` is the one list of what can leave this computer** (Settings, Help card `privacy.js`, `docs/privacy.md` written by `python3 tools/privacy_doc.py`, the README section).
  `tests/test_privacy.py` fails when a backend module calls `urlopen`, `build_opener`, `HTTPSConnection`, `HTTPConnection` or `create_connection` and is not named in an entry's `code`, when a web address in the backend or a
  script is not covered by an entry's `hosts` (or by `NOT_A_CONNECTION`, which needs a reason), when a script fetches an absolute address or a page loads a script or stylesheet from another site, and when a `tester*.py`
  module could reach out. **A new connection goes in `privacy.json` first**, with when, what is sent and how to stop it, then the document is written again. The service files `ai_providers.py` and `ai_signin.py` are covered by the `ai` entry.
- `project_index.py` (Files' Projects part, 29 November 2026): `listing()` is the library plus the slicers' recent projects (`orca_import.scan(presets=False)`), newest first.
  `read_details` reads a project from its path part by part (`safe_zip.open_archive` takes bytes or a path): slicer, plates, the colours used and heads, whether it carries a picture,
  and the sliced time and weight from `Metadata/slice_info.config` (`<plate>` with `<metadata key="prediction">` in seconds and `key="weight"` in grams, checked against OrcaSlicer's
  `bbs_3mf.cpp` and `PartPlate.cpp`; a DOCTYPE is refused; none when the project was never sliced). Details are cached by path, mtime and size; a call reads at most
  `DETAILS_PER_REQUEST` (4) uncached projects or `DETAILS_SECONDS` (2.5), the rest are `detail_state: "pending"` and the page asks again; over `DETAIL_MAX_BYTES` (96 MB) is `too_large`.
  **The slicers' folders are read only after `set_slicers(True)`** (`<data>/project_settings.json`, `POST /api/projects/settings`, this computer only); with no answer or no, `_scan`/`_find`
  return nothing and no slicer path is touched. Every path comes from `orca_import.find_project`, never from the browser. `open_project(key, plan, loaded, again, convert)` brings a copy in
  (a different file with the same name is never overwritten: `_free_name`), runs `converter_3mf.inspect` (ready, no settings, unknown) then `convert`, saves the U1 copy `<name>_U1.3mf`,
  keeps the earlier copies of a changed project as `<name>-before-<yyyymmdd-hhmmss>.3mf` and records which library file came from which slicer item in `<data>/project_links.json`
  (`changed` is the slicer file's mtime or size differing from the record). A conversion error does not stop the copy: the result carries `problem`. `reveal(key, "open"|"show"|"orca")` starts the
  computer's own .3mf program or file manager (`os.startfile`, `open`, `xdg-open`; unverified on Windows and macOS; only `.3mf` opens). `"orca"` starts Snapmaker Orca itself (`slicer_app()`: the Slicer's engine path, else `slicer_bridge_part1.found_elsewhere()`, preferring a path that names Snapmaker; `listing()` carries its name as `slicer_app`; on a Mac a path inside `.app/` goes through `open -a <bundle>`, elsewhere `Popen([program, path])` detached; 14 December 2026). Routes: `GET /api/projects`, `GET /api/projects/thumb`,
  `POST /api/projects/open|reveal|settings` (module `file_library`; `converter` off means a project opens as it came). The recorder points `DEJAVU_ORCA_DIR` at a folder that does not exist so a
  developer's real project names never reach the public demo.
- `insights.py` (evidence thresholds), `orca_import.py` (recent projects from eight slicers' data
  folders; paths never sent to the browser), `selfcheck.py`, `readiness.py` (ok / note / bad per
  check, `next` names the paste block).
- `model_maker.py`: four-tool image tiles, layer stacks, swatch sheets, heightmap meshes; only small
  RGB grids reach Python; no image library and no guessed estimates.
  Routes belong to `photo_studio` (writes also need `file_library`). `colour_calibration.json` keys
  include saved spools, nozzles and layer thickness; physical colours still need measured swatches.
- `tool_setup.py`: per-printer preparation records; real writes use read-back, never FORCE.
  `/api/tools/assignments` is local settings under `filament_inventory`; `/api/tools/compatibility`
  and the physical filament write belong to `printer_control`. Fitted nozzle readings are never changed.
- `remote.py` (Settings → Away from home): runs Tailscale's own CLI (`status`, `serve --bg`,
  `serve --https=443 off`), never Funnel. Share and stop answer 403 unless `_this_computer()`
  (Serve keeps the phone's Host header). Tests use a stand-in `tailscale` (`tests/test_remote.py`).
- `fleet.summary_for` tolerates missing heads; a row that still fails keeps the printer's name.
- `websocket.py` is also the client framing for `moonraker_client.py` and shadows PyPI's
  `websocket-client`, so `backend/` must stay first on `sys.path`.
- `led_status.py`: decision logic and simulation. `color_check.py` uses `companion_sensor.py` for
  physical observations and simulation only for demo printers. `calibrate(toolhead, step)` records a white or
  dark reference from the head's latest reading (under 5 s old, no quality flag) through `sensor_calibration.py`
  (AS7341 and TCS34725; `reconcile()` drops a calibration when the chip, channel or assignment changes; a
  colour the companion sends itself is left alone). `print_gate._filament_match` adds `measured` evidence per head
  (`color_check.evidence`, `advice`): advice only, demo printers get a repeatable simulation with no advice, and
  `printer_control._start_locked` records a start that went ahead against the sensor (`colour_overrides.json`).
  The companion API saves explicit per-printer channel/sensor bindings, retains readings only in memory,
  expires captures at 30 seconds and never gives optical print approval.
  **Colour checker hardware (25 November 2026):** firmware in `hardware/colour-checker/code.py` (copied to `frontend/colour-checker/` for the setup window;
  `tests/test_colour_checker_files.py` keeps them equal). It reaches the app by Wi-Fi (the Pico posts; the app never calls it) or USB (`frontend/colour-bridge.js`).
  `companion_sensor.py` also keeps: optional `settings` (a white reference stores them; `sensor_calibration.same_settings` decides if a sample may be
  coloured; `average` is neutral), `info`, `command_result`, an in-memory `unassigned` list (a refused reading from an unassigned sensor is how it announces
  itself), a one-command-per-head queue (`queue_command`, delivered once in the reply to the sensor's next reading, `COMMAND_TTL_S` 120) and `server_time` as a
  WHOLE number (a CircuitPython float cannot hold a Unix time: never put an epoch time in a float on the Pico). `color_check.connection_info` (route
  `/api/colorcheck/connection`, in `NOT_RECORDED`) gives the home-network addresses. `app.py` `_note_page` ignores `DejaVu1-sensor/` agents so a powered sensor
  cannot keep the server running. `colour_bench.py` records labelled bench samples (routes `/api/colorcheck/bench`, `bench/delete`) and holds the sums;
  `tools/colour-bench.py` reports. It must never quote a rate from fewer than `MIN_SPOOLS` spools and counts spools, not readings.
  `tools/colour_pico_sim.py` runs the real firmware file on a computer against stand-in modules; `tools/colour-holder.py` writes the STL parts.
  **Steady readings and options (19 December 2026, `colour_prefs.py`):** `<data>/colour_checker_prefs.json` holds `sensitivity` (relaxed 60/120, normal 40/90, strict 25/60 as
  match/close RGB distances; `tolerances()` feeds `color_check.compare`), `smoothing` (off 1, steady 5, very_steady 9 readings), `on_screen` and `names` (T0 to T3, 24 characters).
  `companion_sensor` keeps a per-head `history` of good readings only (calibrated, no flags, confidence at least `MIN_CONFIDENCE`, at most `MAX_AGE_S` apart); `colour_prefs.smooth` takes the
  per-channel median of the newest agreeing run and holds one odd reading back as `changing`. `status()` and the real-sensor `check_current_job` carry `prefs`; the printer screen's
  `colourcheck.read()` returns nothing when `on_screen` is False and follows the tolerances. Routes `GET` (`_APP_ROUTES`) and `POST /api/colorcheck/prefs` (module `color_check`).
  **Firmware 1.0.1 (27 November 2026):** `Checker.safe_step` reports an unexpected exception once as an `error` line with code `crash` and carries on; `CRASH_LIMIT` (5) in a row call
  `supervisor.reload()` (Ctrl-C still stops it: `KeyboardInterrupt` is not an `Exception`). Loops are timed with `mono_ms()` (an integer), never the float `time.monotonic()`. A reply that is not
  a JSON object counts as empty, and `Link.sync` calls an answer without `server_time` "not Deja Vu1" (a wrong port). **A reading's stamp is `max(offset + now, last + 1)`, so readings
  must be at least a whole second apart: a harness that runs the period under 1 s makes the app answer "the sensor's clock is ahead".** `tools/colour_micropython_run.py` runs the firmware under
  MicroPython with `tools/mp_shim/` (its stand-in modules; MicroPython has no `ConnectionError` and its `sys.stdin` cannot be replaced, so commands go through `run_line`).
  **Firmware 1.0.2 (19 December 2026):** `spread_too_big` also allows `UNSTABLE_NOISE` (6) square roots of the level, because a band at a few hundred counts spreads by more than 10 % with nothing moving
  (a blue spool read "unstable" most of the time). `tools/colour-setup-check.js` reads `FIRMWARE` from `code.py`.
  `tests/test_colour_lan.py` reaches the server at this computer's network address (the device lock only lets loopback in, so that is the Pico's real case).
  Unverified on hardware: everything above runs only against stand-ins. The firmware's calls were compared with CircuitPython 10.3.2's source and `adafruit_as7341` 1.2.27's source.
  Keep the README's hardware line, `color_check.py`'s
  docstring, `docs/architecture.md`, `docs/hardware-modules.md` and the explain.js note in step.

## Error codes (21 November 2026)

- **Videos (19 December 2026):** `describe()` gives `search` (`{words, url}`, a YouTube search for "Snapmaker U1", the code and its title) only when neither the code nor its guide has a
  video; the printer's `errors.explain` takes the guide's first video when the code has none (`_clip`) and `errors.help_links` lists video, guide, search for the phone sheet.
  `tests/test_error_videos.py` pins 165 codes with a video. Never add a video the wiki does not link.
- `reference/u1_error_codes.json` is Snapmaker's U1 error code reference table (413 codes, levels, modules, the guide and video per code), made by
  `tools/update-error-codes.py` from the wiki; never read it whole, never hand-edit it, say where the words came from. `error_codes.py` reads it
  (`describe`, `search`, `reference`; an unlisted code says so, nothing is invented), `wiki_page.py` turns a wiki page into safe blocks (only https,
  pictures and clips only from the wiki's own host, YouTube by id), `error_guides.py` reads a guide on request (only a slug the table lists, same-host
  redirects, 3 MB cap, kept 14 days in `<data>/error_guides/`, 30 s before a retry), `printer_problems.py` is the one shape for a printer's problems.
- Module `error_help` (core) gates `/api/errors/reference|search|code|guide` and `/api/printer/problems` (current problems, the incident timeline from
  the logbook, the printer's messages). The assistant's `explain_error` tool is gated by it; the instructions have a 13,000-character cap
  (`test_the_instructions_tell_it_to_act...`), raised from 12,000 for that tool, from 12,300 on 10 December 2026 for the parts and plan tools and from 13,000 to 13,300 on 14 December 2026 for `plugin_draft` (AI.4).
- `fleet.summary_for` rows carry `problem`; `logbook` entries carry `incident`. Tester mode records `printer` events with `ev` `problem`.
- The guides are Snapmaker's text: keep them out of the repository and out of the online demo's recording (`/api/errors/guide` is in `NOT_RECORDED`).
- **Play here (19 December 2026, `screen_video.py`, module `screen_video`, an extra that starts off).** The computer plays an error's video on the U1's screen: `start_offers(PORT)` writes
  `{"v":1,"ready":true,"url":"http://<lan ip>:<port>/api/screen-video/stream","key":<token made at each start>}` (or `ready:false` with `why`) into each connected real printer's Moonraker database
  (namespace `dejavu1`, key `player`) every `OFFER_EVERY_S`, again after `OFFER_AGAIN_S`. `GET /api/screen-video/stream?v=&t=&fps=&key=` (in `module_routes()`, answered in `app_get.py` by
  `app._screen_video_stream`): a wrong key 403 (`video_key` in the access log); the key also passes `_locked_out` for this route only (the printer cannot pair); the id must be in `allowed_ids()`
  (the error table's videos); yt-dlp `-J` (cached `INFO_KEEP_S`; Deno is its default JavaScript program, `js_runtime_args()` passes `--js-runtimes node` when only Node is installed), `pick_format`
  (360 to 480p H.264 over http(s)), FFmpeg to rgb24 480x270 at 4 to 15 fps (default 12), `Packer` (565 quantise, XOR delta against the last picture, zlib level 1, a whole picture every `KEY`).
  Stream: `DVS1`, u32 length, JSON head (w, h, fps, title, duration, start, id, captions), then records u8 kind (0 whole, 1 delta, 2 end) + u32 length + data. One stream at a time; FFmpeg is
  killed when the printer hangs up; `idle_stop` waits while one plays (`busy()`). `GET /api/screen-video` (`_APP_ROUTES`) is the status the Printer screen page shows (`ytdlp`, `ffmpeg`,
  `javascript`, `ready`, `why`, `offered_to`, `playing`). Captions: VTT from youtube.com only, 1 MB cap, people-written English before automatic. `privacy.json` entry `screen_video`.
  Tests: `tests/test_screen_video.py` (real FFmpeg and a stand-in yt-dlp script; YouTube refuses the cloud sandbox, so no test asks it). Not run on a real U1.

## Bed mesh care (CARE.2, 10 December 2026)

- `mesh_history.py` keeps each printer's bed meshes (`<data>/mesh_history.<printer>.json`, demo and real apart, at most `MAX_KEPT` 30, dates as epoch seconds in `at`; an identical set of heights updates `seen_at` instead of adding a second record) and reads
  them in words. `analyse(mesh)` is exact arithmetic on `probed_matrix` (row 0 is the lowest Y, the front; each row's first value the lowest X, the left; a higher number is a higher bed): the spread, mean and standard deviation, where the lowest and highest
  points are in words and in bed millimetres, and a least-squares fit of five shapes (tilt each way, bowl or dome each way, twist) whose shares of the variation add to 1, the rest being bumps and dips. `compare(older, newer)` gives the smallest, largest,
  mean, standard deviation and largest change, the biggest spot and how much of the change is a shape shift. **There are no advice thresholds of our own:** `advice()` uses only Klipper's published reference (a printer that can probe its whole bed normally reaches a
  maximum variance of one layer height, from its bed mesh guide) and Snapmaker's page on a severely tilted heated bed (reinstall the plate), and each answer carries its `source`. Nothing claims that heat changes the shape: Klipper's only mention of heat is about the probe's offset.
- `mesh_measure.py` is the guided measure, a server job per printer so a phone going to sleep cannot stall it: the box "The bed is clear" must be exactly `True`; steps clear, heat (optional, 1 to `MAX_BED_TEMP` 120 °C), settle (0 to 30 minutes), probe (the printer's own
  `BED_MESH_CALIBRATE`), keep. Stop works until the probe begins; a running probe cannot be cancelled except by Halt and a firmware restart, so `can_stop` goes false (decided under the lock, with the stop flag) and the message says so. The heater goes off afterwards when the job
  turned it on and "turn off after" was chosen, and always on a stop or a failure. If Deja Vu1 restarts while it heats the bed stays at its target (the job lives in memory only). `refuse_if_running` keeps a print start, the older Probe button and Load or Clear of a mesh
  waiting while a measure runs (`app_part1._CONTROL_ACTIONS`, `printer_control._start_locked`).
- Routes: `GET /api/printer/mesh/history` (`?layer=` for the advice, 0.04 to 0.6, default 0.2) and `GET /api/printer/mesh/measure` (`{"job": ...}`) in `_DATA_ROUTES`; `POST /api/printer/control/mesh-measure` and `mesh-measure-stop` in `_CONTROL_ACTIONS`;
  `POST /api/printer/mesh/keep` and `forget` in `app_post.py` (records only, so watch-only allows them). All are module `printer_control`; with no printer and no demo they answer exactly `{"connected": false, "demo": false}` (409 for the POSTs).
  The practice printers' probes lean a little more each time (`printer_extras.demo_mesh(profile, run)`, `mock_moonraker.tune("bed_mesh")` counts `mesh_runs`) so two kept demo meshes differ the way real ones do.
- Tests: `tests/test_mesh_history.py` (the arithmetic on hand-made meshes, the comparison, advice, keeping), `tests/test_mesh_measure.py` (the job on practice printers with a stepped clock, over HTTP, and against `tests/fake_moonraker.py`, whose `BED_MESH_CALIBRATE` now
  makes a 5 by 5 mesh; `RealPrinterAPI.prepare_fake()` is the hook a subclass uses to add objects to the stand-in), `tests/test_mesh_care_source.py` and `tests/test_mesh_browser.py` (`node tools/mesh-check.js`).
  **Not run on a real U1:** a measure with the bed heated, the probe's real duration, and the front and left orientation (Klipper's documentation says it; the existing map assumed it).

## Head care (CARE.1, 10 December 2026)

- `head_wear.py` keeps what each head has done and when it was last looked after (`<data>/head_wear.<printer>.json`, demo and real apart, a log of at most `MAX_LOG` 200 records). Two sources, nothing invented: the printer's own lifetime
  counters per head (`counters(state)`: tool changes, retries and errors from `toolheads[T].swaps / swap_retries / swap_errors`, `None` when unreported, never 0) and print hours per head from the history (`hours_by_head`). A
  history row counts toward a head only when `toolheads_known` is not False; a job with no head list goes to `other_prints` and `other_hours`. See `printer-link.md` for `heads_named`.
- **Care tasks and where their numbers come from:** `TASKS` has two, both from Snapmaker's core components guide (`GUIDE`, its video `VIDEO`, the address the error table lists): pogo pins every 4 to 6 months (soon at 120 days,
  late at 180, a month is `MONTH_DAYS` 30) and steel pins and balls cleaned and greased quarterly (soon at 72 days, late at 90). **Snapmaker publishes no number of tool changes between care jobs, so none is built in.** The owner may type
  their own limit (`set_limit`, 1 to `MAX_LIMIT`): due soon at 80 % of it, overdue at it, counted from when the job was recorded. A task nobody has recorded is `unrecorded`, with no reason sentence and no due date.
  The printer's own message `0001-0523-0000-0037` (`SWAP_CODE`) shows as a printer-wide notice with Snapmaker's sentence from the error table (`_printer_said`), not against one head, because the sub-module is not proven to name a head;
  it hides once every job's `recorded_at` is newer than the message.
- `status(...)` writes nothing (`storage.load_json` repairs a damaged file by itself); `mark_done` (a day from 2020-01-01 to today, a head the printer reports, a known task id, and **only a U1**: the guide is Snapmaker's for that model, so any other printer is refused in words) and `set_limit` (0, empty or None clears it) write. `across(printer_ids)` ranks every head in the farm by tool changes
  (most first, `None` last) with each head's care and last-care date, and skips a printer it cannot read. `reset()` is for tests; `forget_printer` is called by `sandbox.py` (and for the mesh history) on teardown.
- Routes: `GET /api/printer/heads` and `GET /api/fleet/heads` (module `maintenance`; the fleet one is in `_FARM_ROUTES`), `POST /api/printer/heads/done` and `/limit` in `app_post.py` (records only, so watch-only allows them; 409
  `{"connected": false, "demo": false}` with no printer and no demo). The online demo answers the POSTs with a refusal in words (`app-demo.js`); `tools/online-demo/record.py` seeds care records on the practice printers before recording.
- Tests: `tests/test_head_wear.py` (counters, hours, the tasks and their reasons, the limit, `across`, which heads a file names, over HTTP, and against `tests/fake_moonraker.py`), `tests/test_head_care_source.py`, `tests/test_heads_browser.py`
  (`node tools/heads-check.js`). **Not run on a real U1:** whether real extruders report the three counters as read, whether a real history carries tool lists or per-slot weights, and which head message 0037 refers to.

## Calibration helpers (CARE.3, 11 December 2026)

- Files: `calibrate_read.py` (pure: parsers for the lines a U1 prints, `settings_facts`, `build_reading`, `compare_offsets`, the machine-state names), `calibrate_records.py` (`<data>/calibrate.<printer>.json`: heater tunings, vibration compensation settings,
  kept copies of the head offsets; demo and real apart, `MAX_KEPT` 60 / 40 / 40, oldest dropped first), `calibrate_jobs.py` (the runs), `calibrate_view.py` (what the card shows, `GUIDANCE` is Snapmaker's own text from its official video guides, with `GUIDE_URL`),
  `moonraker_calibrate.py` (the real printer's side, a mixin of `MoonrakerPrinter`: see `printer-link.md`) and `mock_calibrate.py` (the practice printers' side; every figure it makes up is labelled demo).
- **What the card does and does not do.** It reads each heater's temperature and target, the limits and switches the printer's configuration gives it (`max_temp`, `allow_pid_calibrate`, `ignore_pid_json`, whether a tuning waits for `SAVE_CONFIG`), the vibration compensation the printer runs now, each head's offset,
  pressure advance and smooth time, and the printer's own calibration state (`machine_state_manager.main_state`, `extruder_offset_calibration.calibration_step`). The tuning numbers it shows are the ones a run printed. It runs two jobs, both with the printer's own commands: a heater tuning (`PID_CALIBRATE HEATER=<name> TARGET=<t>`) and a vibration compensation run (`SHAPER_CALIBRATE`), plus a read of the current shaper (a bare `SET_INPUT_SHAPER`). **Head offset
  calibration and the dynamic flow calibration cannot be started from the app** (Snapmaker runs them from the touchscreen and, for flow, as a print): the card keeps a copy of the offsets the printer reports now, compares later readings with it in millimetres and quotes Snapmaker's
  guidance. `SAVE_CONFIG` is never sent (`gcode_tools._FORBIDDEN`); where a U1 keeps a result is the printer's own business, and the card says what the printer printed and what it reads back afterwards, never "saved".
- **No Stop.** Klipper has no way to cancel either run from here, so the page says so before it starts and only Halt (and then a firmware restart) ends one. `calibrate_jobs.refuse_control(route, printer_id)` (called in `app_post.py` before every control action) refuses every other
  printer control with a sentence naming the run while one lasts, except `/api/printer/control/estop` and `/restart` (`ALLOWED_WHILE_RUNNING`); `refuse_if_running` keeps a print start out (`printer_control._start_locked`). Runs are one per printer, on a server thread, so a sleeping phone cannot stall them.
- **Limits come from the printer.** `printer_control.pid_plan` needs a U1 that lists `PID_CALIBRATE`, a heater the printer reports, `allow_pid_calibrate` not forbidding it, and a target from `MIN_PID_TARGET` 30 °C to the lower of the app's own limit (300 nozzle, 120 bed) and that heater's `max_temp`;
  `shaper_plan` needs the plate confirmed clear (`clear` exactly `True`), `SHAPER_CALIBRATE` listed and an accelerometer set up; both refuse while a print, a bed mesh measure or another calibration runs. **There are no thresholds of our own for an offset or a tuning being "bad".**
- Routes (module `printer_control`): `GET /api/printer/calibrate` and `GET /api/printer/calibrate/job` in `_DATA_ROUTES`; `POST /api/printer/control/pid-tune` `{heater, target}`, `shaper-tune` `{clear}` and `shaper-read` in `_CONTROL_ACTIONS`; `POST /api/printer/calibrate/keep-offsets` and `/forget`
  `{kind, id}` in `app_post.py` (records only, so watch-only allows them). With no printer and no demo they answer exactly `{"connected": false, "demo": false}` (409 for the POSTs). `sandbox.py` calls `calibrate_records.forget_printer` on teardown.
- The online demo answers the POSTs with a refusal in words (`app-demo.js`); `tools/online-demo/record.py` keeps offsets on each idle practice printer and runs one heater tuning and one vibration calibration on the first before recording.
- Tests: `tests/test_calibrate_read.py`, `test_calibrate_records.py`, `test_calibrate_jobs.py` (practice printers, over HTTP, and against `tests/fake_moonraker.py`, which now stores the G-code it was sent, prints the tuning and shaper lines and answers `GET /server/gcode_store`; its `tune_delay` and
  `mute_responses` make a run slow or silent), `test_calibrate_care_source.py` and `test_calibrate_browser.py` (`node tools/calibrate-check.js`). **Not run on a real U1:** that its configuration and objects carry the fields the card reads, what its `PID_CALIBRATE` and `SHAPER_CALIBRATE` print
  and how long they take, where it keeps the result and whether it keeps it across a restart, and the head offsets after a real offset calibration.

## Safe controls (CARE.5, 11 December 2026)

- `control_safety.py` (no printer I/O) is the one place for the rules behind the hands-on controls; `control_view.py` is what `GET /api/printer/safety` returns (`locks`, `limits`, `bed_advice`, `motion`). Every refusal says why, in words.
- **What a running or paused print locks** (`LOCKED_IN_A_PRINT`, each with its reason): home, jog, move, extrude (only while `printing`: a paused print may extrude, for a filament change), tool, feed, motors off, bed mesh and macros. Heating, fans, speed, flow, pressure advance, the nozzle height nudge, lights and runout switches stay open (`ALWAYS_OK`). A lost link, a waiting state, a heater tuning, a vibration run and a bed measure lock everything but the stops (`NEVER_HELD`: Halt, pause, cancel, restart).
  Moves also wait while the printer has not said whether it is homed (`homed_axes` None or empty) and extruding waits while no head is on the toolhead. `printer_control.run_macro` calls `refuse_in_a_print("macro", state)`: a macro's own text can move the head or change what is loaded and the printer does not say which.
- **Nozzle off the bed:** `z_floor(state)` is the printer's lowest Z plus `Z_MARGIN_MM` 0.1, raised by a negative Z offset the printer reports; `z_refusal` refuses a jog or move that would go under it (naming the room left) and a move down when the position is unknown; a move up is never refused. `nudge_refusal` keeps a nozzle height nudge down above the floor and needs the offset and position.
- **Heaters:** `heater_ceiling(limits, heater, app_max)` takes the lower of the app's ceiling (300 nozzle, 120 bed) and the printer's own `max_temp` for that heater (`mock_moonraker.heater_limits()`, from `moonraker_calibrate.heater_limits()`, which never raises; `{}` for practice printers). `set_temperature` and `set_bed_temperature` refuse above it, naming the limit and where it came from.
- **One motion at a time:** `one_motion_at_a_time(printer_id, route)` wraps every action in `ROUTE_TO_ACTION` in `app_post.py`; a second one on the same printer raises `ControlBusy` (409 `{"error", "busy": true}`) until the first returns. Another printer, any setting and every stop pass. A new control route must be in `ROUTE_TO_ACTION`, `ALWAYS_OK` or `NEVER_HELD` (`test_every_control_route_is_classified_so_a_new_one_cannot_slip_in_unchecked`).
- **Bed advice:** `BED_TABLE` is Snapmaker's published bed range per material for the **textured PEI plate** (the multi-colour printing guide, section 2.2, `SOURCE` names the page and the day it was read, 11 December 2026; a test compares every row with the guide's). `bed_advice(state, plate, ceiling)` returns a state (`ok`, `conflict`, `none`, `other_plate`, `printing`, `above_limit`),
  `suggested_c` (the middle of the overlap, rounded half up), the range, each head's row and why. A material the table lacks, a plate the table does not cover and heads whose ranges do not overlap get **no figure**. The plate is `<data>/control_safety.json` (`POST /api/printer/safety/plate`, a value from `PLATES` or 400). Nothing here ever sends a temperature: the page does, when the person presses.
- Routes: `GET /api/printer/safety` (module `printer_control`, in `_DATA_ROUTES`; the recorder picks it up) and `POST /api/printer/safety/plate`. With no printer and no demo they answer exactly `{"connected": false, "demo": false}` (409 for the POST).
- Tests: `tests/test_control_safety.py` (the table against the guide, the advice cases, the floor, the heater ceiling, the locks, the route classification, one motion at a time with a two-thread race, practice printers, and a stand-in real printer with its own limits), `tests/test_safe_controls_source.py`, `tests/test_safe_controls_browser.py` (`node tools/safe-controls-check.js`).
  **Not run on a real U1:** whether its configuration gives each heater's `max_temp` as read, whether the textured PEI plate is the one on a given printer (the plate list is the person's to set), and how Klipper answers a move while the head is mid-motion.

## Head swap, colours by height, bonding and firmware commands (COLOUR.2, COLOUR.3, COLOUR.5, SLICER.9, 11 December 2026)

- **Head swap (`head_map.py`, pure).** The printer keeps a table that says which physical head prints each colour the file names (`print_task_config.extruder_map_table`, 32 entries; the first four are the heads). The firmware refuses to change it during a print and gives it back to the identity itself when a
  print ends, fails or is cancelled, so a swap is for the next print only. `table_from`, `state_fields` (`head_map_table`, plus `extruder_map` with only the changed pairs), `refusal(state)` in words, and `target(body, now)` accept `{"reset": true}`, `{"table": [..]}` (a permutation of four) and `{"colour": "T0", "head": "T2"}` (a swap, so each head is used once).
  `MoonrakerPrinter.set_head_map` sends `SET_PRINT_EXTRUDER_MAP CONFIG_EXTRUDER=<colour> MAP_EXTRUDER=<head>` only for the slots that change, puts earlier slots back when one is refused and reads the table back before it says it worked; the practice printers keep the table in `live["head_map_table"]`
  and `start_print` maps each required colour through it (`mock_moonraker_part1._record_failed_job` and `_finish` reset it). Route `POST /api/printer/control/head-map` in `_CONTROL_ACTIONS` (classified in `control_safety`). `print_gate._head_panel` gives the table and whether it may change, `_head_suggestions` offers a swap only when it leaves
  fewer refusals than now (at most one per colour, three in all) as a fix of kind `head`; `_filament_match` already reads the map, so each row says which head it will print on (`prints_on`).
- **Colours by height (`colour_runs.py`, pure; `print_preview.py` reads the file).** `summarise` turns the extrusion per layer and tool (the prime tower left out) and the pause commands (`M600`, `M601`, `PAUSE`, with the layer before them) into `{kind: none | one | by_height | mixed, tools, bands, tool_changes, pauses}`; `words` says what the file contains and never what the printer does with a pause. Route
  `GET /api/print/colours?file=` (`print_preview.colours`: a library file or a sample; `{file, reason}` when it cannot be read; in `_DATA_ROUTES`, recorded per file by `tools/online-demo/record.py`). Choosing colours by height in the Slicer is built (14 December 2026, `slicer_colours.py`, see `slicing.md`); markers in the Slicer's Preview are not.
- **Material bonding (`material_bond.py`, pure).** `MATRIX` is Snapmaker's published bonding table for the U1 (PLA, PETG, TPU, PET, ABS, ASA, PC, PA; "+" strong, "-" bondable, 16 strong pairs and 12 bondable; `SOURCE` names the page and the day it was read). `family` folds PA-CF and PA-GF into PA and gives None for a material the table lacks (PVA, PCTG, a carbon-filled PLA);
  `check` and `notes` say one sentence for each **bondable** pair on the plate (weaker, and Snapmaker says Beam Interlocking in its slicer strengthens the joint) and nothing for a strong pair, an unknown pair or one material. `print_gate._bond_notes` uses the file's expected materials, else the heads that will print, through `prints_on`; the gate carries `bonding` and the sentences join `info`.
  `tests/test_material_bond.py` compares the matrix with the page's rows literally. **Separate prime towers per material group are not possible:** the engine prints one tower per plate. The Slicer instead suggests the head whose material bonds with all the others for the tower's walls and offers Beam interlocking (`slicer_colours.tower_choice`, 14 December 2026).
- **Firmware commands (`firmware_commands.py`, pure; SLICER.9).** `gcode_tools.analyze` returns `commands` (`{word: {count, line}}` as Klipper reads each line, comments cut, at most `MAX_COMMAND_NAMES` 300 different words, `commands_capped`). A printer's firmware answers a command it has no handler for with an "Unknown command" note and carries on: nothing stops, and what the command should have done does not happen.
  The printer's own list is the `gcode` object's `commands` table, which holds every handler (its macros too, with `help` on some): `MoonrakerPrinter.command_names()` (`moonraker_calibrate.py`) asks `GET /printer/objects/query?gcode=commands` at most every 20 s and never raises. **`GET /printer/gcode/help` is not the oracle: it leaves out a command with no help text.** A printer in an error state keeps only its start-up commands, so the check is not made then.
  `firmware_commands.check` returns `state` `checked` (missing commands named in file order with count and first line; a missing pause command gets its own sentence saying the print does not stop there), `cannot_tell` (a real printer that gave no list, or an error state) or `practice` (a practice printer has no firmware to ask: nothing is said) or `none`.
  `print_gate._firmware_check`: a `checked` answer with missing commands is a **warning** (never a block); `cannot_tell` is an info line (not shown for an error state, which the gate already blocks); the gate carries `commands`. No list of commands is written from memory.
  **Not run on a real U1:** that its `gcode` object reports the table as read and which commands a U1 file calls that its firmware lacks.

## More colours than heads (COLOUR.6, 12 December 2026)

- `colour_split.py` (pure, no printer I/O; details in `slicing.md`). Routes: `GET /api/colours/split?name=` (`_colour_split` in `app_part1.py`, module `converter`; a project that
  cannot be split answers `{"over": null, "jobs": null, "swaps": null, "reason"}`) and `POST /api/colours/split/jobs` and `/swaps` in `app_post.py` (modules `converter` and
  `file_library`; the copies are saved through `file_library.save` as `<name> (job k of n).3mf` and `<name> (hand swaps).3mf`, origin `colours`; refusals are 400 in words).
  `GET /api/colours/plan` adds `hand_swaps` (the stored plan, or `{"pauses": [], "problem"}` when it is damaged). `colour_runs.swap_fields` and `print_preview` carry the swap
  comment into Confirm Print's colour words. The recorder asks the GET for every file.

## Send to phone: share links (FILES.4, 11 December 2026)

- `share_links.py` keeps short-lived download links in memory only: a key from `secrets.token_urlsafe(24)` (32 characters, the one credential), a separate short id for the list, ten minutes (`TTL_SECONDS`), at most twelve (`MAX_LIVE`), a count of how often the phone asked. A link stores the kind (`library` or `timelapse`), the name and the printer id the person pressed; **the file is found again on every request by the library's own name check (`file_library.clean_name`) or `timelapse.saved_video_path`, never from the phone**.
- Routes (all in `app_post.py`/`app_get.py`, **this computer only**: `_this_computer()` runs before anything else, so a paired phone cannot make, list or stop a link): `POST /api/share {kind, name}` (module `file_library` or `timelapse`; refused in words when the access choice is "only this computer" or this computer has no home-network address; returns `url`, `qr` rows, `seconds`, `expires_at`, `size`), `GET /api/share` (the open links, **never a key**), `POST /api/share/stop {id}` or `{all: true}`, and `GET /s/<key>` (`app.py` `do_GET` hands it to `GetRoutes._send_share`). `/s/` is outside `/api/`, so `_locked_out` does not gate it: an unpaired phone can open a link even with "paired devices only" on, on purpose (documented in `docs/security.md`); with "only this computer" `do_GET` refuses it before it is reached. An unknown, ended or stopped key all get the same 404 page in words; a module switched off gets a 403 page. The file goes out through `_send_file_ranged` as an attachment with `Cache-Control: no-store`.
- **The key must never reach the window or a log**: `log_message` writes `/s/(a shared file's link)` for any `/s/` path (a refused request is logged), the list route leaves keys out, nothing is saved to disk. `tests/test_share_links.py` (30 tests) checks each. A new route that touches a link must keep the this-computer check first (`ShareSource` reads the order).
- `tools/security-audit.py` asks `/api/share` and a made-up `/s/<key>`. `privacy.json` has a "Sending a file to your phone" entry (scope: your network).

## Your changes (15 December 2026; `your_changes.py`, `docs/your-changes.md`)

- `<data>/your-changes/` holds `style.css`, `script.js`, `files/` (pictures and fonts by `_FILE_NAME`, `MAX_BYTES` 2 MB each), `AGENTS.md` and `CLAUDE.md` (the AI guide,
  rewritten from `reference/your-changes-guide.md` by `refresh_guide()` in `app.main`, only when the folder exists) and `NOTES.md` (never touched). `setup()` never overwrites
  a file. `<data>/your_changes.json` is `{"on", "held"}`; `active()` is on, not held and a file present. **No route writes the files**; `GET /api/your-changes` is the status
  (the folder's path only for `_this_computer()`), `GET /api/your-changes/<name>` serves only while active (404 JSON otherwise; `read()` never follows a path or a link) and
  `POST /api/your-changes` `{action: on|setup|open}` is this computer only (403 `this_computer_only`). `stamp()` rides on `/api/app/alive` (cached for 1 s, sha256 of the
  two files' mtimes and sizes). `backup.py` calls `hold('backup')` when a restore carries the folder. The route is in the recorder's `NOT_RECORDED`.

## Split server files (19 November 2026)

- `app.py` keeps the route tables, the security checks and `DejaVuHandler`; its helpers are in `app_part1.py`, its GET
  answers, WebSocket and timed dispatch in `app_get.py` (class `GetRoutes`) and its POST answers in `app_post.py`
  (class `PostRoutes`). `DejaVuHandler(PostRoutes, GetRoutes, SimpleHTTPRequestHandler)` takes them on as mixins, so
  `self.<anything>` works as before. `app.py` imports every helper back, so `app.<name>` still works.
- `ai_assistant.py` is `ai_assistant_part1.py` to `part3.py` (the last holds functions that call each other) plus a
  short `ai_assistant.py` that imports them all back; `moonraker_client.py` keeps `MoonrakerPrinter`, with helpers in
  `moonraker_client_part1.py` and the state and job translation in `moonraker_client_part2.py`. `_count` is defined in
  both parts as it was twice in the old file; the later one (part 2) is the one every caller uses.
- `slicer_bridge.py` (jobs, the engine run) with `slicer_bridge_part1.py`; `engine_installer.py` (download, check and keep the Snapmaker Orca engine) and `slicer_working.py` (the Slicer's working profile); `mock_moonraker.py` (the fleet and every
  printer function) with `mock_moonraker_part1.py`; `tester_report.py` (a short module: the zip, thinning) with
  `tester_report_part1.py` to `part4.py` (the findings, the Aggregator, the stalls and code pointers) and `tester_report_render.py` +
  `tester_report_top.py` (the pages and their shared top).
- Names that tests replace on a module (`app.EXTRA_HOSTS`, `app.SLICE_GRACE`, `tester_report.thin_files`,
  `slicer_bridge.subprocess`, `mock_moonraker.is_real` and the like) stay in the original module with every function
  that reads them, so a replacement still reaches every caller. `app.py` hands `_install_update` and `phone_link` to
  `app_post.py` after defining them.
- New code goes in the part for its area; a name used elsewhere is imported from the original module as before.

## Tester mode (`tester.py`, `tester_report.py` + parts, `tester_report_render.py` + `tester_report_top.py`, `tester_study.py`, `tester_questions.py`)

`tester_report_render.py` holds report.html, findings.md and the zip's README; `tester_report.py` imports them.

- Module `tester` is opt-in (`modules.TESTER_ALWAYS_ON = False`): a `setting`, off by default; only the Settings switch or
  `DEJAVU_TESTER=1` turns it on (18 December 2026: the setup tick and the "Something felt off" button are gone; module state
  version 4 switches off a saved "on" that a tester build wrote by itself, unless `_tester_chosen` says the person chose it). `DEJAVU_TESTER=0` keeps a run out of the
  record: the module reads off with `locked_off` on its `/api/modules` row, every `/api/tester/*` route answers 403 (the module
  gate) and `tester.record` and `tester.ingest` write nothing. Setting the flag True gives back the always-on build (kind `core`,
  `set_enabled("tester", False)` raises). The
  switch is cached for a second; `tester.refresh()` after a change makes it immediate.
- Events are JSON Lines under `<data>/tester/events-YYYY-MM-DD.jsonl` (`events-archive.jsonl` holds old days summed up).
  `backup.py` and `memory.py` skip the folder. Nothing is sent anywhere; the tester saves a zip
  (`GET /api/tester/report.zip`) and attaches it to a GitHub bug report themselves. `POST /api/tester/events` takes the browser's batch
  (at most 400 events; only the kinds and fields in `tester._BROWSER`, in the shapes it lists, so no field can carry
  typed text; every event may carry `q`, its order within the visit); `GET /api/tester/report.html?theme=` is the in-app
  viewer (CSP `default-src 'none'`). A note needs words or a tag.
- The kinds the browser sends: session, setup, screen (with `via`), click (`how`, `btn`, `mods`, `dbl`, `x`, `y`, `gap`, `role`),
  change (a switch, slider or list place, never words), key, long, req, err (`stack`, `ctl`, `pstate`), printer, fps, feature,
  note (`tag`, `err`), onboarding (the setup wizard and the tour, each step when it is left), perf (start-up timings, page memory),
  net (offline, the live link closing), study (the questions' funnel) and resize. A new field goes in `_BROWSER` with its shape.
- `tester.mask()` runs on every string, in the browser's events and the server's own, and again in `thin_files`. It hides
  addresses, keys, Wi-Fi names, serial numbers, `/Users/<name>/` folders, and file, printer and spool names the
  app knows (`_known_private()`; names live in memory only, the disk holds salted hashes in `ids.json`). A file shows as
  `file_label()`: "file 3, .3mf, 2.4 MB". An inline replacement carries no dot (`file 3 (3mf)`) so it is never masked again.
  Version strings (`version`, `from`, `to`, `facts`) go through `version_text()`: 1.0.0.123 is a firmware, not an address.
  A Wi-Fi name is masked only when labelled (`ssid=`, "Wi-Fi name"); unquoted names the app doesn't know can leave a few words,
  so the zip says it is readable first and question 4 asks testers to leave the network's name out.
- Server hooks are one line each and never raise: `live_feed.publish_event` (print events) and `_detect_locked`
  (connects and drops), `app._dispatch` (refused POST commands, 500s, and `note_handler` for answers over 1.5 s), `_confirm_print`
  (Confirm Print), `printer_control` (start), `slicer_bridge._work` (slices), `/api/convert`, `app.main` (last update and
  `install_hooks()`, which also starts a sampler that notes the server's memory, processor time, threads and free disk every five
  minutes). Camera and time-lapse pictures are plain images, so those routes call `tester.note_feature()`.
  `MoonrakerPrinter.version_facts()` reads only `server.info` and `machine.system_info`, both allowed in watch-only mode. Which
  `product_info` field holds the U1's firmware version is not verified: every version-named field is recorded.
- Routine background `GET`s arrive as five-minute summaries; every other request, and every failed or slow one, is one
  event. Past `EXPORT_LIMIT` (20 MB) `thin_files` replaces the oldest routine events (clicks that were not slow, working requests,
  screen visits, smoothness samples) with one `thinned` line per day and name; errors, slow actions, notes and printer events are
  never thinned, and the report counts before it thins. `compact()` does the same on disk past 40 MB.
- The 22 questions (`tester_study.py`, `<data>/tester/study.json`, version 2): no round, no length, no end date. `describe()` gives when
  recording began, how many are answered and when the report was last saved. Answers are masked and capped; `delete_all()` removes the
  file. A version 1 file (the 52-question build) is set aside under `earlier_answers` and never shown or exported, because `q7` meant a
  different question there. `tester_questions.py` holds the 22 questions in nine sections in the exact words of the private repository's
  `outreach/tester-feedback-questions.md` (`test_tester_study` compares them when that repository sits next to this one); only 16 and 17
  are optional and have the `didnt_try` choice; `finding` marks the free answers (19 and 20) that go to the findings list. Routes: `GET
  /api/tester/study` (`?questions=1` adds the questions, the answers and the hints) and `POST /api/tester/answers`; both answer 403 when
  the module is off. There is no `POST /api/tester/study` any more.
- The report's feature rules are `tester_report.FEATURES` (22 features, each with its section of the 22 questions, or None); `CATEGORIES`
  names the kinds of error and what each means, `ROUTE_AREAS` ties a request to a part of the app. `_findings()` (part 1) builds the
  ranked work list. Every item has an `origin`: "app" (a script or server error, a failed slice or conversion, a refused command, a slow
  press, a freeze, a stall, a tester's note or answer) or "condition" (the printer off, the network down, the computer asleep, the disk
  full). The ten worst app items rated high or medium carry `fix_first` 1 to 10: that is the list both pages open with
  (`tester_report_top.py` builds the headline strip, Fix first, Around the app and More findings for report.html and findings.md, and
  holds the formatting helpers). Each item also has `screens`, `trail` (the last presses), `count`, `sessions` and `code`, the files to
  open (`tester_report_part4.py`: `code_for()` takes a script error's own file and line, else the module that answers the route, else the
  screen's scripts; `ROUTE_CODE` and `AREA_CODE` name only files that exist, a test checks). Requests the browser found slow are grouped
  by `find_stalls()` into stalls: three or more requests on two or more routes that waited at the same moment, with what the server was
  running (from the server's own `slowroute` events and each route's usual time: a route that normally answers fast is what waited, a
  job that normally takes seconds is what it waited for), whether the wait was inside the server or before it reached it, and a
  condition when the computer slept or was offline. Presses that were slow during a stall are not reported again as slow controls.
  `lost_link()` makes requests that failed with "Failed to fetch" one finding (a condition), each loss tied to a restart, a sleep or an
  offline period when the record shows one. The zip holds `report.html`, `findings.md`, `report.json` (schema 3: adds `headline`,
  `stalls`, `lost_link`, `quiet_periods`), `events.jsonl` and `README.txt`. The report holds no script and loads nothing from outside;
  everything in it goes through `_h()`. `tester.note_slice(job, receipt, output)` records a failed slice's exit code, why, and the engine's
  whole `stdout` and `stderr` (`tester.mask_output`, masked in pieces, up to `MAX_OUTPUT`); the slice event's `report` field starts with the
  outcome so its 1,200-character cut never loses the cause.

## The AI assistant

- `ai_providers.py`: every way to reach a model (`PROVIDERS`: the ChatGPT plan as an `account`, two
  subscription programs, 29 key services, two local, one custom); any number stay connected. Two wire formats only (Anthropic
  Messages, chat completions). `describe()` is the only thing the browser sees; error text passes
  through `_scrub`; `_http` follows no redirect and sends a key only over https or to a local host.
  Never hard-code a model name except `DEFAULT_MODELS` (a test checks `PROVIDERS`): lists come from
  the service (`_model_rows`, `_suggest`), `codex debug models` or `CLAUDE_ALIASES`. `ask()` returns
  a `Reply` (text plus `.usage`). The plans' programs get the instructions in a file and the request
  on standard input, never in the command line. After changing an address run
  `python3 tools/check-ai-services.py` and update the date above `PROVIDERS`.
- `ai_vault.py`: where a key rests (DPAPI, `security -i`, `secret-tool`, else the 600 file). Every
  save is read back; a failure falls back to the file and sets `describe()["problem"]`. The record
  fields `api_key` and `api_key_sealed` are blanked by backup.py. Windows and macOS paths are
  untested on those systems. `DEJAVU_KEY_STORE=file` forces the file.
- `ai_assistant.py`: the model never calls the printer. It writes ```` ```action ```` JSON blocks naming a
  tool in `TOOLS`; each tool calls `printer_control` (the same checks as the Printer page) plus
  `LIMITS` (Z floor, read-only G-code allowlist `_SAFE_GCODE`, 12 steps a request). A new tool needs
  a level (read | safe | ask | handoff | proposal), a `_label`, a module in `_GATES` if it has one, a
  place in `_OFFLINE` if it needs no printer, and a test in `tests/test_ai_assistant.py`.
  `start_print` only returns a handoff; never let a tool start a print or send free G-code.
  `JUMPS` is the map of places the assistant can open (`open_page` `to`, with a card `spot`); a new card
  worth reaching gets a row. `_lib_name` finds a file named without its extension. `_card()` gives the
  chat a small picture of a result. Print watch settings live in `_watch_settings` (looks, sensitivity,
  notes, first_layer, compare, confirm, notify); `_watch_one` takes a second picture before pausing.
  Modes: advice, ask, balanced, free (default), open. Only `HIGH_STAKES` asks in free; `never_ask`
  holds the tools the owner released. The instructions (`_system`) must not change between
  requests: readings travel in the message (`chat()`), so services can reuse the instructions.
  `_check_allowed` applies module switches, watch-only and the restart hold. Conversations are saved
  to `<data>/ai_chats/<id>.json` (pictures left out, newest 80 kept) and reload after a restart; a turn
  runs on its own thread inside `selection_only(printer)`. `chat()` takes an attached photo (`_picture`).
- **Parts and the Slicer plan (CREATE, 10 December 2026; `part_check.py`, `part_versions.py`, `assistant_create.py`).** `part_check.measure` reads a model's triangles once (corners welded within a micron) and gives size, exact volume,
  weight if solid (volume times the density of the material; named a ceiling, because a print uses less) and whether the shell is closed (every edge shared by two triangles that agree which way is out; gaps, flipped faces and pieces are counted).
  Above `MAX_FULL_CHECK` (450,000 triangles) only size, volume and weight are worked out; a file over `MAX_CHECK_BYTES` (30 MB) is not read. `part_versions` keeps `<data>/parts.json`: a part is a name and versions, each a library file with what was measured
  on it. `_save_model`, `_edit_model`, `_make_shape`, `_build` and `_cut_holes` (ai_assistant parts 1 to 3) record the next version; a library model that is not yet a part starts one (STL, 3MF and OBJ). **Nothing here deletes or replaces a file**
  (`file_library.free_name` picks a free name; Forget removes the record only), and a version whose file was edited or deleted since says so instead of showing old figures. The model card carries `part`, `part_name`, `version` and `check`.
  Tools `parts` and `part_check` (level read) and `part_use` (safe) put it in words; `slicer_plan` is a `proposal` gated by `auto_print` that returns `{proposal: 'slicer', changes, why, steps}` and **starts nothing**: steps use the key `do`
  (`add` a file or part with 1 to 20 copies, `clear`, `arrange`, `orient`, `set` checked by `process_settings`, `slice`, `send` to `confirm` or `queue`, which needs an earlier slice and ends the plan), at most 24, each with its own `words`, and a refusal
  begins `Step N:`. Routes: `GET /api/parts`; `POST /api/parts/start|use|recheck|rename|forget` (records only; in the online demo's recording). The plan is carried out in the owner's browser (`slicer-plan.js`, `frontend.md`).
  Tests: `tests/test_part_check.py`, `tests/test_part_versions.py` (the plan's rules too), `tests/test_parts_api.py`.
- `ai_signin.py`: Sign in with ChatGPT for open-source apps (developers.openai.com/siwc: register with
  `dynamic_agent_client`, PKCE, a loopback listener on 127.0.0.1:1455 or a pasted address, the ID token
  checked against OpenAI's keys with a standard-library RS256 check, tokens in `ai_vault`, refreshed
  five minutes early, revoked on sign-out) and Claude Code's `claude auth login --claudeai` run with the
  code passed on standard input. Its timers are daemon threads. Answers for the ChatGPT plan go through
  `ai_providers._ask_chatgpt` (Responses API, `store: false`, `stream: true`).
- Routes: `/api/assistant`, `/api/assistant/thread`, `/api/assistant/chats` (GET, in `_APP_ROUTES`),
  `/api/assistant/watch/picture` (GET), POST verbs under `/api/assistant/` (key, forget, select, models,
  check, signin, test, chat, decide, stop, clear, watch, watch/now); provider failures answer 502 with
  words.

## Security (1 December 2026; `docs/security.md` is the public version)

- **Who may use the app** is `pairing.mode()`: `anyone` (default), `paired`, `this_computer`, kept in `<data>/access.json` (`require_pairing: true` alone reads as `paired`).
  `app._locked_out` gates every `/api/` request and the live link; `this_computer` also answers a non-API GET with a refusal page (`_refuse_page`) and `app._listen` binds
  `127.0.0.1` at the next start (`app_part1.LISTENING` says what is open now, `GET /api/security` says `restart_needed`). `_locked_out` asks `pairing.lock_enabled()` first
  (a test stubs it). Routes: `POST /api/pairing/mode` (paired: this computer or a paired device; anything else: this computer only), `POST /api/pairing/lock` (off: this computer
  only), `POST /api/pairing/devices/revoke-all`, `POST /api/security/log/clear` (this computer only), `GET /api/security` (the Security card: mode, listening, addresses,
  devices, recent, summary, the headers, limits). Devices keep `address`, `agent` (`pairing.browser_name`: "Chrome on Android", never the rest of the User-Agent) and `last_seen`
  (memory, written at most every 5 minutes).
- `access_log.py`: commands (POST) from a device that is not this computer and refusals (`not_paired`, `this_computer_only`, `other_site`, `wrong_name`), newest 200,
  repeats within a minute add to `count`, `QUIET` routes are skipped, a failed write never breaks a request. `app._note_command` runs in `do_POST`'s `finally`, so the entry can
  appear a moment after the answer. **`backup.NEVER_SAVED`** (`paired_devices.json`, `access.json`, `access_log.json`) stays out of backups and is dropped from older ones when
  restored (a restore must never bring back an unpaired device).
- `security_headers.py` is the one place for the page policy (`page_policy`, `inline_hashes`, `PERMISSIONS_POLICY`, `describe`); `app.end_headers` sends it on HTML pages that
  are not under `/api/` and sends `frame-ancestors 'self'` on everything else, or the sender's own stricter policy (`_send_bytes(csp=...)`, the tester report). Inline scripts of
  `offline.html` and `welcome.html` are allowed by hash. **A frame built from text inherits the page's script policy**: a plugin's pane is served as its own document
  (`GET /api/plugins/pane-frame`, `plugins.pane_document`, its own policy, theme sent by `postMessage`), never as `srcdoc`.
- `DejaVuServer` closes a connection when `MAX_CONNECTIONS` (256) are being answered (per server instance). `file_library.clean_name` gives Windows device names a trailing `_`.
  `outbound.send` refuses any scheme but http and https. `photo_studio._refuse_declarations` runs before an XML part of a 3MF is parsed (the same rule as `plate_project._xml`).
- Checks: `tests/test_security.py` (access choices, the log, headers, refused requests, hostile names, limits, the pane document, planted secrets, backups, page source),
  `tools/security-audit.py` (every GET asked twice in an empty data folder; the second round must change no file), `tools/csp-check.js` (every screen under the enforced policy,
  a plugin pane, two probes), `tools/security-check.js` (the Security card). Bandit (`pip install bandit; bandit -r backend -ll`) reports nothing at medium or high; each exception
  has a `# nosec` note with its reason, and `hashlib.sha1(..., usedforsecurity=False)` cannot be used because CI runs Python 3.8.
- **The printer's side (2 December 2026).** `gcode_tools.FIRMWARE_SETTING` (worded from Klipper's G-Codes reference) makes a pre-flight *warning* per command (`firmware_<name>`, one code each so none
  hides behind another's "more like this"); `SAVE_CONFIG` is in `_FORBIDDEN` (an error: it restarts Klipper); `PID_CALIBRATE` past `MAX_NOZZLE_C` or `MAX_BED_C` is `nozzle_too_hot` or `bed_too_hot`;
  `validate_command` refuses all of them (the editor and the AI never insert one); `firmware_setting(cmd)` reads one typed command. `SET_GCODE_VARIABLE` is left out on purpose (vendor profiles use it).
  `POST /api/printer/control/gcode` from a device that is not this computer refuses them (403, `this_computer_only`, access-log reason `settings_command`); the AI's `_gcode` allows read-only G-code only.
  `rate_limit.py`: a sliding window per connecting address (never a header), `PRINTER_LIMIT` 60 for `PRINTER_PREFIXES` routes and `OTHER_LIMIT` 300 for the rest per `WINDOW_SECONDS` 10;
  `NEVER_HELD` (estop, pause, cancel) and `access_log.QUIET` routes are never counted; `app._too_fast` answers 429 + `Retry-After` and logs `too_fast` for other devices only; `/api/security` carries
  `limits.commands` and `commands_held`. **It is off under the test runner unless `DEJAVU_RATE_LIMIT=1`** (the suite posts hundreds of commands a second from one address), like `storage.py`'s data folder.
  `forget_keys.py` + `POST /api/security/forget-keys` (this computer only, body `{confirm: true}`): AI keys through `ai_assistant.forget`, a ChatGPT sign-in, `pairing.unpair_all`, then every `*.json` and hidden
  `.name.json.prev` in the data folder through `backup._clean(..., paths=False)` (blank secret-named fields and address credentials; **`paths=False`, or the data folder's own paths turn into `@DATA@`**),
  written with `storage._write_atomic` (**never `save_json`: it copies the old file to `.prev`, which keeps the key**); `ai_keys.json` and `paired_devices.json` lose their `.prev`; then `fleet.sync_real_printers()`.
  `app_updates.origin()` says where this copy came from (`update-origin.json` is written when a release's checksum matches; a newer `BUILD.json` install wins; a git folder or a hand-made copy says so); it rides
  in `status()` as `origin` and shows under the version card (`#vc-origin`). Nothing is signed, and the card says so. Checks: `tests/test_security_printer.py` (31), `tests/test_app_updates.py` (origin), `tools/security-check.js` (Forget all keys).
- **The Console and a print (2 December 2026).** `printer_control.send_gcode` refuses `MOTION_COMMANDS` (G0 to G3, G28 to G30, G90 to G92, M82 to M84, M18, the levelling and probing commands, T0 to T3) while the printer is printing or paused,
  with the same reason the buttons give (`motion_refusal`; a comment is not a command; heating, fans, speed, flow, pressure advance, reading commands and M112 stay open). A plugin's `send_gcode` line meets the same rule.
  `GET /api/printer/control/console` returns up to 80 lines (it was 30). `tests/test_console_log.py`.
- **Keys in what the page reads (13 December 2026).** `fleet._public` sends `moonraker_url` and `camera_url` through `storage.mask_address` (a login inside an address becomes `SECRET_MASK`); the page never used the camera address. `tester._KNOWN_KEYS` (and the same list in `frontend/tester.js`) masks a Telegram bot token (`\d{6,12}:` and 30 or more token characters). `ai_assistant_part1._gcode` refuses text with a second line instead of joining it.
- Not built: an update signature check. Unverified on Windows and macOS.

## Plates, spool tags and low stock (COLOUR.7, 14 December 2026)

- `plate_advice.py` (pure): Snapmaker's published plate tables for the textured PEI and smooth PEI plates (bed range and glue per material, two shop pages) and the wiki's Build Plate Guide (smooth PEI: glue strongly recommended for everything but PLA, at most 105 °C; the graphic effect plate: never glue, at most 80 °C), each answer with its `source`. `advice(plate, materials)` gives the glue lines; `gate_lines(plate, materials, bed_type)` gives Confirm Print's lines, including a warning when the file was sliced for another plate than the one set for the printer (the printer takes its nozzle height from the file's plate). No figure of our own.
- `control_safety` keeps the plate **per printer** (`<data>/control_safety.json`: `{"plate": last, "by_printer": {...}}`, at most 50); `bed_advice` carries `glue`; `print_gate` adds the plate lines after the bonding notes.
- `spool_tags.py` (pure): what a spool's tag says, from `filament_detect.info[channel]` (VENDOR, MAIN_TYPE, SUB_TYPE, RGB_1, temperatures, DIAMETER, WEIGHT, OFFICIAL, CARD_UID) and `print_task_config` (`filament_official`, `filament_sub_type`); `from_tag` is True (Snapmaker tag), False (set by hand) or None (the printer does not say). `MoonrakerPrinter` subscribes `filament_detect` only where the printer lists it; each head in `toolheads` carries `tag`. The Filament card lists the heads' tags with "Add to my spools" (brand, material, colour, weight from the tag, marked estimated).
- `filament_inventory`: `brand` on a spool, a low-stock line (`<data>/filament_settings.json`, default 100 g, 0 turns it off, at most 5000; `POST /api/filament/low {grams}`), `/api/filament` carries `low_spools` and `low_grams`, and a print that takes a roll under the line adds `low` to the finished event (a 12 s toast).
- Tests: `tests/test_plate_and_spools.py`. **Not run on a real U1:** that its firmware fills `filament_detect` as the published source reads, and a real RFID spool.

## When a print stops, and other ways in (22 December 2026)

- `black_box.py`: `watch(pid, state, tell)` runs on every live tick for real printers only; frames and readings stay in memory until a stop, then `_write` saves
  `<data>/black_box/<pid>/<id>/`. Ids must match `_ID` in full (an empty id would name the whole folder). A cancelled print shows as `ready` on a real U1.
  Pauses and cancels never count in the tally (`COUNTED`). `memory.py` and `backup.py` skip the folder.
- `finish_print.py` (pure) + `finish_job.py` (reads the file, saves the new one). `_State` follows the skipped layers, `_join` hands them over. The proof is
  `tests/finish_print_reader.py`, which shares no code with it: change one, never both together. A file without M73 minutes gets its layers' share of the slicer's total.
- `print_ahead.py`: the layer a short spool runs dry on (`finish_print.scan`, last three files kept) and colours that look alike (CIELAB, Machado 2009). Advice only.
- `terminal.py` (`start.py --terminal`) and `mcp_server.py` (`start.py --mcp`) are clients of the running app over 127.0.0.1: no rule of the app is repeated in them.
  Everything a printer or a file names goes through `terminal.plain` before it is drawn (control characters could steer the terminal).
- `ai_bridge.py` decides what another AI app may do. It uses the assistant's `TOOLS`, `_check_allowed` and `_needs_yes`; levels ask, handoff and proposal, and `_NEVER`, are always
  refused. A new assistant tool is offered by its level alone, so give it the right one. `/api/ai-bridge/*` POSTs answer this computer only.
- `mcp_server.py` speaks both eras of the protocol (per-request `_meta` from 2026-07-28, `initialize` before). Nothing but messages may reach standard output.
- `radio.py`: the search goes through `outbound.send`; the browser plays the station itself (`media-src` in the page policy).
