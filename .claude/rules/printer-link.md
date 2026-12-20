---
paths:
  - "backend/moonraker_client.py"
  - "backend/mock_moonraker.py"
  - "backend/live_feed.py"
  - "backend/fleet.py"
  - "backend/discovery.py"
  - "backend/refind.py"
  - "backend/printer_control.py"
  - "backend/printer_extras.py"
  - "backend/moonraker_files.py"
  - "backend/stock_camera.py"
  - "backend/camera.py"
  - "backend/webrtc_relay.py"
  - "backend/webrtc_camera.py"
  - "backend/timelapse.py"
  - "backend/watch_only.py"
  - "backend/update_hold.py"
  - "backend/machines.py"
  - "backend/remote.py"
  - "backend/print_preview.py"
  - "tests/fake_moonraker.py"
  - "tests/test_real_printer.py"
  - "frontend/printer-page.js"
  - "frontend/printer-extras.js"
---

# Talking to a real printer

Deja Vu1 has run on a real Snapmaker U1 with stock firmware 2.1.2 (see `docs/testing.md`, the live run of 22 November 2026). It talks to
Moonraker: one WebSocket per printer for live state, HTTP for commands, history and uploads.
Upstream code (u1-moonraker, u1-klipper, the Extended Firmware, paxx12/v4l2-mpp) is GPL-3: match
its behaviour, never paste it.

## Connection

- The U1 answers on 7125 and on port 80 (its web server forwards to Moonraker).
  `Endpoint.other_door()` and `MoonrakerPrinter._switch_door` try the other after two misses;
  `/api/printers/test` tries `fleet.web_port_variant` too. The saved URL never changes.
- `fleet.normalise_url` keeps only scheme, host and port and turns `192.168.1.50` into
  `http://192.168.1.50:7125`. At most 12 printers, in `<data>/fleet.json`. Reconnects wait at most
  `RECONNECT_MAX` (10 s). `ComputerWoke` (wall clock ran, monotonic didn't) drops a link at once
  after sleep.
- Sign-in: `discovery.key_from_login()` uses the printer's web login once (`/access/login` then
  `/access/api_key`) and returns only the API key. Never store or log the password.
- Find printers: mDNS, then port 7125 on each home /24 (`home_networks`). Look further
  (`wider=True`) adds common home networks and the tailnet (`remote.tailnet_places()`). `probe`
  reads `/machine/system_info` for the serial and `machine_type`.
- `refind.py` keeps each U1's serial; after 90 s silent it searches at most every 10 minutes and
  moves an entry only on the same serial (`fleet.move`, event `printer_moved`).
- `discovery.network_hint(url)` explains a printer on another network in words. There is no relay.
- A U1 is `print_task_config` OR product_info `machine_type` "Snapmaker U1"; its own name comes
  from `machine.system_info` product_info.device_name.

## Live state

- `live_feed._tick_one` (250 ms) publishes the reading before `_detect` and side effects (each
  guarded, logged once a minute). It keeps each real printer's print state in
  `<data>/live_state.json` so a finish during a restart is still seen; such a finish has no print
  summary, so no filament is deducted for it.
- `_catch_up_if_quiet`: printing and no status update for 5 s means `printer.objects.query` every
  2 s; state carries `reading_age_s` and `reading_directly`.
- `toolhead_position` is motion_report `live_position` (`position_source: "live"`), else toolhead
  `position` labelled `"commanded"`; `homed_axes` is reported. `state.sync` carries Klipper's
  `file_position` and `live_position` less `homing_origin` for the twin, and `extruding` from
  motion_report `live_extruder_velocity`.
- `display_status.progress` (Klipper's last M73 progress, else the bytes' progress; Status_Reference.md) is subscribed through `_BASE_OBJECTS` only when the printer lists the
  object, and arrives as `display_progress` for `print_eta.py`.
- Each head's own counters ride in `toolheads[T]`: `swaps`, `swap_retries`, `swap_errors` from Klipper's extruder `switch_count`, `retry_count` and `error_count` (`None` when unreported; the stand-in gives `120+i`, `i % 2`, 0).
  **Which heads a print used (10 December 2026):** `filament_from_metadata` guesses T0 for a file with one filament type or colour and no tool list, which is right for "what to load" but must never count as head wear.
  `heads_named(meta)` (`moonraker_client_part1.py`) is True only for a non-empty `referenced_tools` or a per-slot weight list (`filament_weights` or `filament_weight`) of at least two entries with one above 0. History rows carry
  `toolheads_known` (`bool(required) and heads_named(meta)`), live jobs carry `toolheads_named` (`job_from_metadata`), and `_finished_record` combines it with the tool numbers it found. A simulated printer's job has neither key
  and counts as known. Moonraker's documentation says `referenced_tools` is omitted when the slicer does not give it; `docs/real-printer.md` says the U1's metadata has `filament_weight` per filament and no `referenced_tools`. Used by `head_wear.py`.
- A `link_lost` state disables Pause, Cancel and Home and never offers the firmware restart. A fresh
  page gets `{"connected": false}` instead, and the empty state names the added printer.

## How fast the printer answers (COCKPIT.4, 2 December 2026)

- `MoonrakerPrinter.latency()` is the middle, best and worst of the round trips in the last 90 s (`RTT_WINDOW`): a WebSocket ping's pong (`WebSocketClient.ping` remembers when it was sent, `receive` times the
  pong whose payload is `dv`, then calls `on_rtt`) and quick questions only (`RTT_METHODS`: `printer.objects.query`, `printer.objects.list`, `printer.info`, `server.info`; a macro or file listing says nothing
  about the link). Impossible figures are dropped; `None` until something was timed. It rides in `snapshot()` as `state["latency"]` (with `connected_at`) and in `diagnostics()`. A simulated printer has none.
- `retry_now()` ends the wait before the next attempt (`_pause`, which also stops at once when the client stops); `mock_moonraker.retry_link(id)` is `None` for a printer with no link and
  `POST /api/printers/retry` answers 400 in words then. `tests/test_link_latency.py`.

## Error codes from the printer (`printer_problems.py`, `error_codes.py`)

- The U1's firmware reports a problem as level, id, index, code (`CodedException.structured_code` is `level-id-index-code`, four digits each) in four
  places, all subscribed or handled here: `print_stats.exception` (`_BASE_OBJECTS`; cleared by the firmware on resume, restart and cancel, so it counts only
  while the print is paused or stopped), `exception_manager.exceptions` (standing problems; subscribed only where the printer lists the object),
  `notify_exception_notification` (one raised, with `timestamp`) and `notify_exception_status` (the standing list), and codes written in message text
  (`print_stats.message`, Klipper's state message, `!!` G-code replies). A printer without them behaves as before.
- `translate_state` builds `state["problem"]` (the most important) and `state["problems"]` through `printer_problems.collect/public`, and puts the wiki's
  title and the code in `state_message` ("Paused: Printing Anomaly (0002-0523-0000-0038)"). A pause with no code and no message stays "Paused". Never show
  `print_stats.exception` while printing: a stale one is ignored on purpose.
- `MoonrakerPrinter.messages` (80 lines) keeps problems, `!!`/code replies and shutdown reasons; `recent_messages()`. Seen on a real U1 (22 November 2026): a dirty-bed pause and the Halt
  shutdown, both in the Logbook; the field and notification names still come from the firmware's source and a pause's code on screen was not recorded. `tests/fake_moonraker.py` `raise_exception` /
  `clear_exception` raise one the way that firmware does.
- `live_feed._note_problems` judges the code appearing, not the state changing (the code can arrive after the pause): it publishes `printer_problem`,
  `logbook.record_problem` (one entry with an `incident`, adopted again after a restart for 12 h), `tester.note_problem`, and `logbook.clear_problem` when
  it goes. `automations` "error" fires for state error or a problem at level 2 or more. Demo printers raise real table codes (`_attach_problem`).

## What the printer announces (CARE.6, 11 December 2026)

- `printer_announcements.py` (pure: notification to words, hostile input to nothing) and `moonraker_announce.py` (the `PrinterAnnouncements` mixin of `MoonrakerPrinter`) keep six notifications in the printer's list of messages (`messages`, 80 lines shared with the problems), read from Moonraker's JSON-RPC notifications, update manager and devices pages on 11 December 2026
  and, for the one those pages do not list, from its source (`components/power.py` sends `power:power_changed`; the web socket names a notification `notify_` plus the part after the colon): `notify_update_refreshed` (kind `update_available`), `notify_update_response` (`update`),
  `notify_cpu_throttled` (`throttled`), `notify_announcement_update` and `_dismissed` (`announcement`, with `priority` and an https-only `link`) and `notify_power_changed` (`power`). Each row has `time`, `kind`, `key`, `detail`; a state row replaces its earlier row (one per kind and key) and is dropped when the printer says the state is over.
  **Not kept, on purpose:** a changed file list (On the printer reads the list live every 10 s), process statistics, the job queue, webcams and the sudo alert.
- **When an update is waiting** (`updates_available`): the system entry with `package_count` above 0; an entry with `commits_behind` only when that list is not empty; any other entry when `version` and `remote_version` are both known (not `?`) and differ; invalid or corrupt entries never. The status is read once per connection (`GET /machine/update/status`, `_read_updates`, 404 means no update manager and says nothing),
  because Moonraker pushes it only after its own check, which can be hours away; a read, so watch-only allows it. Deja Vu1 never installs an update.
- **Two get a notice in the browser** (`take_notices` per printer, `mock_moonraker.take_printer_notices`, `live_feed._note_notices` in every tick, event `printer_notice`, only while module `error_help` is on): an update list that changed, and the processor throttled **now** (flags that do not begin "Previously"; an earlier throttling since start-up is kept in the list but never pops up).
  The same list or flags a second time, or after a reconnect, is not announced again while the program runs (`_notice_seen`; it is in memory, so a restart announces a still-waiting update once more). The page shows the toast (`workshop-part5.js`) and the Care card's "What the printer said lately" gains the kinds and a "Read more" link (`errorhelp.js`).
- **Not verified on a real U1:** that its Moonraker has an update manager (the U1's firmware updates come from Snapmaker itself), announcement feeds or power devices, and that `notify_cpu_throttled` can ever arrive: Moonraker's page says it needs `vcgencmd`, a Raspberry Pi tool. A printer that sends none of them shows nothing new.
- Tests: `tests/test_printer_announcements.py` (the words for the documented examples and for hostile input, a real client against `tests/fake_moonraker.py` for each notification, the status read on connect, nonsense not dropping the link, a long feed not pushing problems out, watch-only, the route over HTTP, the live feed event once).

## Commands

- `printer_control` builds standard Klipper G-code after checking every value; motion is refused
  mid-print, tuning is not. Both paths go through `mock_moonraker.tune()`.
- A command the printer refuses is shown as refused, in words. Every Cancel asks twice.
- **Head swap (COLOUR.2):** `MoonrakerPrinter.set_head_map` sends `SET_PRINT_EXTRUDER_MAP CONFIG_EXTRUDER=<colour 0..31> MAP_EXTRUDER=<head 0..3>` for each changed slot. The printer refuses it while printing or paused ("not allowed to set extruder map during printing!") and clears the table itself when a print ends, fails or is cancelled
  (read from its published firmware source), so the app asks only when the printer is idle, puts earlier slots back when a later one is refused and reads `print_task_config.extruder_map_table` back (3 s) before it says it worked. `translate_state` carries `head_map_table` (the first four, only when every entry is a head number) beside `extruder_map`. **Not run on a real U1.**
- **The printer's command list (SLICER.9):** `MoonrakerPrinter.command_names()` (`moonraker_calibrate.py`) reads the `gcode` object's `commands` table with `GET /printer/objects/query?gcode=commands` (every command with a handler, macros included; at most every 20 s; `None` on no link, no answer or no table; never raises). `GET /printer/gcode/help` is not the source for "does the printer know this command": it leaves out commands that have no help text.
- The U1 ignores PAUSE over a skipped object (`pause_resume.py`); `pause_print` says so.
- Watch-only mode (`watch_only.py`): `HttpTransport.request` allows only GET and `READ_POSTS`
  (objects query, emergency stop, login) and `MoonrakerPrinter._call` only `READ_CALLS`; anything
  else raises `WatchOnly` (409 `watch_only: true`). E-stop and the camera always pass; simulated
  printers are unaffected. `DEJAVU_WATCH_ONLY=1` forces it on for one start.
- Update hold (`update_hold.py`): from an update or restart on, every write raises `UpdateHold`
  (409 `updating: true`); reads and the emergency stop pass; writes on the wire get `WRITE_GRACE`
  (20 s); it lapses after 90 s. Never add a "wait for the print" check to updates: the printer runs
  its file by itself.
- `printer_extras.py`: the Printer page's on-request readings (macros, mesh, endstops, G-code help,
  temperatures, feeding) through `mock_moonraker.printer_reading(kind)`. Names follow Snapmaker's
  published U1 config (cavity_fan, cavity_led, e0..e3_filament, AUTO_FEEDING). Pins are shown,
  never switched (on the U1 they are heater switches). Feeding runs `AUTO_FEEDING EXTRUDER=n`.
- The bed mesh (`printer_extras.mesh_from_status`) reads Klipper's `bed_mesh` object: `profile_name`, `mesh_min`, `mesh_max`, `probed_matrix`, `profiles`. Row 0 of `probed_matrix` is the lowest Y (the front), each row's first value the lowest X (the left), and a higher number
  is a higher bed (Klipper's bed mesh guide and `bed_mesh.py`); every `BED_MESH_CALIBRATE` saves itself as profile `default` unless `PROFILE=` says otherwise and is active at once. A real U1 gave its mesh to the card on 22 November 2026 (`docs/testing.md`); that the U1's rows
  run front to back was not checked. Keeping, reading and measuring are in `backend.md` "Bed mesh care". A running probe cannot be cancelled, only Halt (`M112`) and a firmware restart.
- Calibration reading (CARE.3, 11 December 2026; `moonraker_calibrate.py` is the `PrinterCalibrate` mixin of `MoonrakerPrinter`, the parsers are in `calibrate_read.py`, the runs in `calibrate_jobs.py`, see `backend.md` "Calibration helpers"): `printer_reading("calibration")` asks
  `GET /printer/objects/query` for each head's heater, `extruder_offset`, `pressure_advance`, `smooth_time`, the bed heater, `machine_state_manager`, `extruder_offset_calibration` and `configfile`, and `GET /printer/gcode/help` for the commands the printer lists. The parsed configuration
  (`configfile.settings`, which can be large) is read **once per connection** and only a few facts are kept (`_calibration_facts`, reset on reconnect). The lines a run prints are heard on the WebSocket (`notify_gcode_response`, fed to every open `ResponseListener` by `_feed_taps`);
  if none arrive the job asks `GET /server/gcode_store` for what followed its command (`responses_after`). Each extruder's status also carries `last_maintenance_count`, which `head_wear.py` does not use yet. A heater tuning can take minutes and a vibration run longer, so
  `tune()` waits up to `_TUNE_TIMEOUTS` (1200 s and 1800 s) and the job thread, not a request, holds that wait. **Not run on a real U1.**
- Heater limits (CARE.5, 11 December 2026): `MoonrakerPrinter.heater_limits()` (in `moonraker_calibrate.py`) returns each heater's `max_temp` from the configuration read once per connection (`_calibration_facts()["heaters"]`), `{}` when the printer has not said (it never raises); `printer_control` refuses a target above it and `control_safety` caps the page's limits by it. Not run on a real U1.
- Printer files (FILES.4, 10 December 2026; `moonraker_files.py` is the `PrinterFiles` mixin of `MoonrakerPrinter`, the helpers are in `printer_extras.py`, the page is Files > On the printer):
  `GET /api/printer/files?limit=` (rows: `path`, `name`, `folder`, `size`, `modified`, `printing`; at most 500; a simulated printer answers `{"files": [], "demo": true}`, no printer
  the exact `{"connected": false, "demo": false}`), `GET /api/printer/files/thumb?path=` (the slicer's picture from the file's metadata, the width nearest 300 px; an empty **204** when
  the file has none, so a list of hundreds makes no console errors; kept in memory per printer, 300 s, 90 s for a miss), `GET /api/printer/files/download?path=` (streamed, Range passes
  through), `POST /api/printer/files/rename` `{path, name}`, `POST /api/printer/files/delete` `{paths}` (at most 50, one answer per file: `deleted` and `refused: [{path, reason}]`, so
  one refusal never stops the rest) and `POST /api/printer/files/fetch` `{path}` (copies a printer file into the library so Confirm Print still checks it). All are module `printer_control`;
  watch-only blocks the two writes. **Facts from Moonraker's file manager:** a move replaces an existing destination without asking, so rename looks at the listing first and refuses a name
  the printer holds; moving or deleting the file in state `printing` or `paused` answers **403 "File currently in use"** (the generic 403 wording blames the API key, so
  `moonraker_client_part1.py` leaves a 403 whose text says "in use" alone and `_refusal` words it: "The printer is running that file right now…"); a thumbnail's `relative_path` is
  relative to the G-code file's folder. `clean_path` refuses a leading slash, `..`, empty parts, control characters and any extension but a G-code one before anything reaches the
  printer. **`fetch_printer_file` never replaces a library file the person added** (`_copy_name`: `name-printer.ext`, up to nine); `file_library.save` replaces a same-named file silently,
  so any new route that saves into the library must choose its name the same way. Not verified on a real U1: whether its firmware lists, moves and deletes exactly as Moonraker's source says
  (the stand-in `tests/fake_moonraker.py` is built from that source), and where it keeps the pictures a slicer leaves.

- **Moonraker's database is how the computer talks to Deja Vu1's screen** (namespace `dejavu1`; a stock U1 refuses uploads to its config folder): `looks` (sent looks), `remote` (watch and look asks),
  `back` (bring Deja Vu1's screen back) and `player` (Play here's offer: the stream address and a key made at each start, written by `screen_video.offer_round`; the screen reads it every 10 s in
  `onprinter/dvscreen/remote.py` `db_step`). The screen only reads these and never runs a command from them.

## Camera

- `stock_camera.py`: tries the camera Moonraker lists first (`/server/webcams/list`; the Extended
  Firmware's `/webcam/snapshot.jpg`, printer host only), then Snapmaker's `camera.start_monitor`
  (WebSocket only, integer `req_id`, `{"state":"failed"}` is a failure), then `monitor.jpg` on
  Moonraker's port and port 80. `GET /api/camera/live` streams MJPEG (15 a second at most).
- `webrtc_relay.py`: the Extended Firmware's WebRTC camera; only request, answer and
  remote_candidate, only to the printer's own host, 64 KB max; the page falls back to pictures
  after 8 s.
- The printer's own recorded videos: `MoonrakerPrinter.printer_videos()` lists the `camera` root (the
  U1's stock firmware keeps recordings there, read-only, as reported by owners on firmware 2.0.0) and
  `timelapse` (moonraker-timelapse). A video plays as it arrives (`HttpTransport.stream`, `printer_video_stream`: Range is passed to
  the printer, so a scrub works) and is never held in memory. Keeping a copy is a background job (`timelapse.start_keep`, one per video,
  streamed to `<data>/timelapse/<printer>/saved/`, which `_prune` leaves alone; `GET /api/timelapse/jobs` reports progress).
- Time-lapse uses `mock_moonraker.camera_snapshot()` per real printer, one bounded capture worker
  per printer, session and module switches rechecked before save.

## Testing without the printer

`tests/fake_moonraker.py` is a Moonraker stand-in built from Moonraker's source. To check the twin
against a "real" printer, run it mid-print walking `virtual_sdcard.file_position` and
`motion_report.live_position` through a real G-code file, add it in Printers and read
`#twin-sync-text` in Chromium. `DEJAVU_MOONRAKER_LOG=1` prints every exchange. The stand-in's `BED_MESH_CALIBRATE` (when a test gives it a `bed_mesh` object through `prepare_fake()`) makes a 5 by 5 mesh with `mesh_runs` counting probes.

- **Spool tags (COLOUR.7, 14 December 2026):** `_BASE_OBJECTS` asks `print_task_config` for `filament_sub_type` and `filament_official` too, and subscribes `filament_detect` (`info`) only when the printer lists that object. `moonraker_client_part2._toolheads` adds `tag` (`spool_tags.for_heads`) to each head. `tests/fake_moonraker.py` carries a `filament_detect` record for T0. Not run on a real U1.
