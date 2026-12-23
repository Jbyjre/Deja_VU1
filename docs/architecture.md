# Architecture

## Overview

Deja Vu1 is one web application, grown from three modules to about thirty-five.
It reads printer state from Moonraker through a single connection per
printer, keeps a live copy of it in memory, decides what to show, and
serves a dashboard - plus its own settings and files (pairing, filament
inventory, notification preferences, the file library, automation rules)
that aren't printer data at all.

```
   Snapmaker U1                         (no printer: demo data)
        │
        ▼
   Moonraker  ── the printer's web API (HTTP + WebSocket JSON-RPC)
        │
        ▼
 ┌──────────────────────────────────────────┐
 │  moonraker_client.py  (a real printer)   │
 │  mock_moonraker.py    (the one interface │  ← the only files that
 │   every module calls; simulated printers │    know where printer
 │   live here too)                         │    data comes from
 └──────────────────────────────────────────┘
        │
   ┌────┼──────┬───────────┬──────────────┐
   ▼    ▼      ▼           ▼              ▼
 maintenance  printer_control  led_status  color_check  ...
   │    │      │           │              │
   └────┴──────┴─────┬─────┴──────────────┘
                      ▼
                  modules.py  ── on/off registry, gates every route below
                      │
      live_feed.py ───┤  ── 250 ms live cache, events, automations, queue
                      ▼
                   app.py  ── HTTP server + JSON API + WebSocket (/api/live)
                      │        (websocket.py: hand-written RFC 6455)
                      ▼
                 frontend/  ── the dashboard in a browser
```

### Which printer?

`mock_moonraker.py` holds a small fleet of simulated printers and, once
you add one by address, real ones. Every call into it answers for the
*selected* printer - the default one (the first real printer if there is
one, otherwise the first simulated one), unless the caller is inside
`with mock_moonraker.use_printer("u1-studio"):`. The web
server wraps every request in that, from a `?printer=` parameter, so every
existing module (maintenance, control, cost, sanity check…) works for any
printer without a single change to its own code. Maintenance logs are kept
per printer; the first printer keeps the original file name, so an existing
log carries straight over.

### Live updates

`live_feed.py` runs one background thread. Every 250 ms - Klipper's own
fixed `SUBSCRIPTION_REFRESH_TIME` in `klippy/webhooks.py`, so no dashboard
can see fresher data - it steps each printer forward, stores a numbered
snapshot, and wakes every waiting WebSocket. It also notices *changes*
(started, paused, resumed, finished, failed, cancelled) and turns them into
numbered events: automations are checked, time-lapse frames recorded, the
queue advanced, and a finished print gets its celebration summary. A real
printer isn't stepped: its own connection thread keeps Moonraker's
WebSocket open and merges each `notify_status_update` into its copy, and
the tick only reads that copy from memory - so a slow or lost printer can
never stall the feed. Each printer is its own step of the tick: one that
fails is logged and skipped, and the others still update.

A control action (pause, start…) doesn't wait for the next tick: the server
sends the command, reads the printer straight back, returns that state to
the caller and pushes it to every other open dashboard at once. The browser
only ever shows what came back - see "honest commands" below.

If a WebSocket can't be opened, the browser falls back to asking
`/api/live/snapshot` and `/api/live/events` once a second, and its status
badge says "Polling 1 s" instead of "Live".

## The one rule

**Only `mock_moonraker.py` (and, behind it, `moonraker_client.py`) knows
where printer data comes from.**

Every module that reads printer state asks it for print history, live
state, or update status and gets back a plain Python dictionary. None of
them contain a URL, an HTTP call, or any knowledge of Moonraker's wire
format.

The result: connecting a real printer didn't change the maintenance logic,
printer control, the LED decisions, the colour comparison or the API's
shape. `moonraker_client.py` translates Moonraker's replies into exactly
the dictionaries the simulation has always returned, and
`mock_moonraker.py` passes each call to it for a real printer. That is also
why the whole project is still testable on a laptop with no printer.

Modules that hold the dashboard's *own* settings - `modules.py`,
`pairing.py`, `access_log.py`, `filament_inventory.py`, `notifications.py` - don't go through
`mock_moonraker.py` at all, because they aren't printer data. They read and
write their own JSON files directly.

## Files

### `backend/mock_moonraker.py`
Pretends to be Moonraker. Generates 38 fake print jobs spread over about two
months, plus mutable live printer state, a console log of commands sent to
it, and simulated update-status. Print history uses a fixed random seed so
it's identical on every run; live state is a real mutable in-memory object -
pause/resume/cancel and temperature changes change what
`get_printer_state()` returns next, the same way a real printer's state
changes and then forgets it on a power cycle (this file resets on restart
too, deliberately).

| Function | Real Moonraker endpoint |
|---|---|
| `get_print_history()` | `GET /server/history/list` |
| `get_printer_state()` | `GET /printer/objects/query` |
| `pause_print()` / `resume_print()` / `cancel_print()` | `POST /printer/print/{pause,resume,cancel}` |
| `set_target_temperature()` / `home_axes()` / `run_gcode()` | `POST /printer/gcode/script` |
| `get_update_status()` | `GET /machine/update/status` |
| `get_current_job_requirements()` | G-code file metadata |
| `upload_file()` / `start_print()` | `POST /server/files/upload`, `POST /printer/print/start` |
| `advance()` | one 250 ms step - stands in for `printer.objects.subscribe` updates |

For a printer added by address, each of these goes to
`moonraker_client.MoonrakerPrinter` instead (see below). The demo and
sandbox hooks refuse a real printer outright.

Each simulated printer also has test and demo hooks - `fail_next(action)`
makes the next command fail exactly as a refusing printer would (raising
`PrinterCommandError`, which the API reports as a 502 with the reason),
and `set_time_scale()` fast-forwards the simulation. The API only exposes
them with an explicit demo request, and never while a real printer is
connected.

The farm sandbox (below) adds more hooks of the same kind, all in this
file: `add_printer()` / `remove_printer()` grow the simulated fleet (up to
24 extra printers; the built-in three can't be removed, and `reset_all()`
drops the extras), and the faults a real farm runs into -
`inject_jam()` and `inject_heater_fault()` (the print stops in error and
lands in history as failed, with Klipper's own wording for the heater
check), `inject_runout()` (the dock errors; the print pauses if that
toolhead was printing), `load_filament()` (a spool swap, right or wrong),
`clear_error()` (a firmware restart), `add_wear()` (completed print hours
added to history, so maintenance comes due by its own counting rather than
by editing its log) and `set_link()` (a network drop: commands fail with
`PrinterCommandError`, readers see the last state that arrived marked
`link_lost`, and the simulation keeps running behind the drop, the way a
printer keeps printing when the Wi-Fi goes). `advance(..., scaled=False)`
takes simulated seconds directly, for the sandbox's "step forward".

### `backend/moonraker_client.py` - the real printer

One `MoonrakerPrinter` per printer added by address (fleet.py's registry,
when the `printer_link` module is on). It keeps a WebSocket open to
Moonraker (JSON-RPC: identify, `server.info`, `printer.objects.list`,
`printer.objects.subscribe`), merges each partial `notify_status_update`
into its copy, re-subscribes after a Klipper restart, pings every 15 s and
reconnects on its own (1 s, doubling, up to 10 s apart). History and file metadata are
fetched over HTTP on a worker thread, so reading them never waits on the
network. Commands go over HTTP, each checked first against a fresh
reading and then read back until the printer reports the change (or said
not to have). Every exchange is kept in a log for the Details panel
(`GET /api/printers/diagnostics`). Written against Moonraker's, Klipper's
and Snapmaker's U1 source - see [real-printer.md](real-printer.md) for
exactly what was read, what it changed, and what can't be checked without
a printer.

`tests/fake_moonraker.py` is a stand-in Moonraker built from the same
source (not a copy of the simulation): real HTTP and WebSocket, partial
updates, `RESUME` that only takes effect a moment later, the U1's
200-with-error refusal, checksum-checked uploads, 50-job history pages.
`tests/test_moonraker_client.py` holds the client to it, and
`tests/test_real_printer.py` runs the whole dashboard against it with the
printer added through the API.

**Demo and real never mix.** Demo data only ever means simulated printers:
a real printer without a live link answers "not connected" even with demo
data on; the fleet overview lists simulated printers only on a demo
request; "all printers" in a broadcast means the real ones, or - with demo
on - only the simulated ones; the sandbox's targets (`all`, `random`, …)
never include a real printer; and the live WebSocket labels every message
by the printer it is about.

### `backend/modules.py`
The on/off registry for every feature. Metadata only - disabling a module
makes its API routes refuse to answer (`403`, `{"module_disabled": true}`);
the code itself is never unloaded. Deliberately not a real plugin system
that runs arbitrary code - that's a security problem this project doesn't
need to take on.

`GET /api/modules` also returns `routes`: which module owns each GET route,
built by `app.module_routes()` from the same tables the gate reads. The
browser uses it to not ask a switched-off module for data at all (a 403
is logged by every browser as a console error); `getJSON` answers such a
request itself with the same `{"module_disabled": true}`. It re-reads the
module list at least every 20 s, so a module switched on from another
device is noticed.

### Modules that need only a Moonraker connection
`maintenance.py`, `printer_control.py` - complete and tested, against the
simulation and against the stand-in Moonraker. `printer_control` refuses
homing while a print runs (a real `G28` would drive the head through it),
and starts one print at a time per printer.

### Modules that read printer history but add their own logic
`comparison.py` ("what changed?" + likely-cause, by pattern-matching your own
past failures - never a prediction, only ever "this looks like what happened
before"), `sanity_check.py` (combines maintenance + LED + colour-check into
one verdict), `cost_calculator.py` (prices filament by material plus
electricity, for both finished jobs and one in progress - extrapolating
grams from elapsed progress, and explicit about that being an estimate).

### Modules that are their own small settings stores
`filament_inventory.py`, `notifications.py` (priority-aware: failures always
send immediately, successes respect configured quiet hours), `pairing.py`
(device pairing by one-time code - connects devices, doesn't gate access;
this dashboard has no login wall and pairing doesn't add one), `backup.py`
(zips the dashboard's own data directory), `camera.py` (a frozen-feed
watchdog; the actual video stream needs a real camera), `updates.py` (reads
`mock_moonraker.get_update_status()`).

### Modules that push this dashboard's data outward
`wled_bridge.py` (pushes dock ring colours to a WLED device over its own
JSON HTTP API) and `home_assistant_bridge.py` (publishes printer state as
REST sensors via Home Assistant's `POST /api/states/<entity_id>`, with a
bearer token). Both, and `notifications.py`'s ntfy / Discord / Telegram
posts, go through `outbound.py`, which turns every network failure into a
sentence (`{"ok": false, "error": ...}`) - a misconfigured strip or HA
instance never takes the dashboard down with it. Each was checked against
the service's own source (`tests/test_outbound.py` has stand-ins that follow
it): WLED ignores a segment it doesn't have unless the request says where
it stops (`wled00/json.cpp`), so every ring segment is sent with its start
and stop, and a one-colour change names every segment; Home Assistant
refuses a state over 255 characters (`MAX_LENGTH_STATE_STATE`) and a
non-admin token; Discord's webhook drops a message silently without
`wait=true`; each service's length limit is respected. Notifications held
back by quiet hours are sent by the live feed once they end, and kept if
they still can't be delivered.

### Send to phone (`backend/share_links.py`, `frontend/share.js`)
A library file or a kept time-lapse can be handed to a phone on the same network by a link that works for ten minutes. `share_links.py` keeps the
links in memory only (nothing on disk, nothing in the log): a 32-character random key for the address, a separate short id for the list, at most 12 open
at once, and the file is looked up again at every request so a file deleted since gives the "link has ended" page. The page asks `POST /api/share`
(this computer only) for a link, draws its QR code, and the phone opens `GET /s/<key>`, which has no `/api/` prefix so the device lock does not stand in its way;
the key is the permission, and `docs/security.md` says what that means. Module switches apply (`file_library`, `timelapse`), and a computer with no home
network address answers in words and makes no link.

### Your changes (`backend/your_changes.py`, `frontend/your-changes.js`)
A person changes the app's look and behaviour from a folder in the data folder (`<data>/your-changes/`), with their own AI or by hand, without
a copy of the project. `style.css` is added after every stylesheet and `script.js` runs after every script, through `GET /api/your-changes/<name>`
(served only while the changes are on, not held and present; only those two names and pictures and fonts in `files/`). `AGENTS.md` and `CLAUDE.md`
are the guide for an AI, written again from `backend/reference/your-changes-guide.md` at every start so it matches the running version; `NOTES.md`
is never touched. `/api/app/alive` carries a stamp of the two files, so an open page on this computer swaps in a saved stylesheet within one poll
and offers a reload for a saved script. `POST /api/your-changes` (`on`, `setup`, `open`) is for this computer only; the on and held state is
`<data>/your_changes.json`, and `backup.py` sets `held` when a restore brings the folder back. `window.YourChanges` gives the script a few calls
(`ready`, `onPlace`, `onPrinter`, `onTheme`, `addButton` through `PageBar.add`, `addStyle`, `go`, `place`, `file`) and catches what it throws.
`?mine=0` opens one visit without the changes. The guide for people is `docs/your-changes.md`.

### Files, G-code and 3D
`file_library.py` keeps G-code / 3MF / STL files under `backend/data/files/`
with cached summaries and thumbnails. Library folders are a name on each file, never a directory: the files stay flat on disk,
`file_folders.json` holds the folder names (so an empty folder survives), `file_library.list_files()` returns `folders` beside `files`, and
`POST /api/files/folder/create|rename|delete|move` change them (a folder's files stay in the library when it is deleted). `gcode_tools.py` walks a G-code file
move by move once and produces metadata, the pre-flight risk check, a
toolpath for the viewer, and small validated edits. It reads every line
**the way Klipper will**: split at `\n` only (`virtual_sdcard.py`),
tokenised with Klipper's own rules (`gcode.py`: upper-cased, words may run
together, a leading `N` line number skipped, only `;` starts a comment),
extrusion relative under `M83` *or* `G91` (`gcode_move.py`), and arcs
followed along their curve with the U1's `gcode_arcs.py` rules - so a file
can't hide an unsafe move in a form the checker skips and the printer runs.
Its result is remembered per file version (size + modification time).
`mesh_tools.py` reads STL and 3MF (following Bambu/Orca-style
`<component>` parts) as a stream - 3MF XML with expat callbacks into compact
arrays, STL a triangle at a time - and draws a PNG thumbnail from an even
sample with a tiny depth-buffered rasterizer, so the largest model an
upload allows takes about 120 MB rather than 1.5 GB. `safe_zip.py` opens
uploaded archives: each part's size is checked before and while it's
unpacked (a zip bomb is refused in words), and every kind of damage is a
worded refusal, never a crash. `sample_files.py`
builds the "Add sample files" set, each labelled for what it is.

### The twin in step with the print
`print_preview.py` (`GET /api/print/preview`) reads the running file once:
the outer walls and top surfaces per head and object, its supports and prime
tower (inner walls and sparse infill are left out: they cannot be seen from
outside), each point with its
time by the file's own feed rates, and a timeline of the nozzle (byte offset
after each move's line, time, x, y, z; at most about 60,000 points, thinned
evenly in time, layer and tool changes always kept). Byte offsets count bytes
(`surrogateescape` keeps every byte), so they match Klipper's
`virtual_sdcard.file_position`. On a real printer `moonraker_client.py`
also subscribes to `motion_report.live_position` (the nozzle now; `toolhead`
`position` is the last command and runs ahead) and `gcode_move.homing_origin`,
and each state carries `sync` = {file_position, file_size, live (less the
G-code offset), speed_factor, extruding}, where `extruding` is
`motion_report.live_extruder_velocity` above zero (null when the printer
doesn't report it). In the browser `Twin3D.sync` (`twin3d.js`)
turns a reading into a moment of the file: the byte read gives the latest
moment possible, and the live position is matched along the path in the 12
seconds before it (height counted four times over). Between readings the
playhead advances at the pace measured between readings, and each reading's
difference is taken up over 0.3 s (a jump only past 5 s). No match within
2.5 mm means a move the file doesn't hold (tool change, park), and the twin
shows the live position. Without a live position (the simulated printer) the
progress fraction places it, as Klipper defines progress from the file
position. Each wall vertex carries its time in the shader, so walls are
clipped by time and appear as they are laid. The timeline also holds the
stretches of extrusion (`timeline.extrusion`, gaps and lengths in
milliseconds, any feature), which the twin uses to show a bead at the nozzle
tip while plastic comes out. `tests/test_twin_sync.py` runs this code in Node
against the sample file.

What moves in the model comes from the printer's readings: `extruder_velocity`
(`motion_report.live_extruder_velocity`, signed, in every state) moves the dashes of the working head's filament
along its tube and turns its spool; each head's filament sensor (`tuning.runout`) begins a
load or an unload, drawn at a typical 25 mm/s because the printer reports no feeder speed; the belts run as the
CoreXY motors do (A = x + y, B = x - y of the drawn head); the chamber light is the cavity LED's colour; a head
slides to or from its dock only when the carriage is at that dock. `tests/test_twin_fx.py` runs these rules in Node.

A real printer's file is downloaded from the printer whether or not Moonraker has
its metadata yet. Up to 32 MB it is read inside the request; a bigger file (or one of
unknown size) is read in pieces by a background job (`preview_reader.py`, with
`preview_store.py` holding the paths in flat arrays), so a file of any size up to 8 GiB
is drawn without being held whole: the answer carries `reading` (bytes, total, percent)
while the job runs and `simplified` when a very long print was thinned. A read that
fails answers with `reason` and `retry_s`, and the browser asks again after 5 s, then a
little longer each time.
Until the layers load, the twin draws the objects' outlines see-through and
says so under the model. A simulated printer may be asked for a sample file by
name (`?file=`); the online demo's recording holds each sample's layers that way.

### Starting prints safely
`print_gate.py` is the Confirm Print summary and the interlock:
`printer_control.start_print()` re-runs it at the moment of starting and
raises `PrintBlocked` when the verdict is "blocked", or "confirm" without
an explicit confirmation. `print_queue.py` runs every queued start through
the same gate. Since 16 December 2026 an item can carry `start_at` (a time
planned by `day_plan.py`, "Fit it to your day"): `start_next` skips it until
then, and the `planned-starts` thread runs `print_queue.start_due()` every 30
seconds, which starts it through the gate with the Print anyway choice the
person made, only while the queue module is on, only on a free printer, and
holds it when a print ended there after it was planned or when it is found more
than `LATE_S` (30 minutes) after its time. `day_plan.plan()`
reads the length and the pauses from the file (the library's estimate, scaled
pause times from `print_preview`), your hours (`day_plan.json`, else the
hours outside notification quiet hours, else 8 to 23) and the printer's time
left, and tries starts every 15 minutes for 36 hours (`GET /api/day-plan`,
`POST /api/day-plan/hours`). `sanity_check.py` now separates blocking reasons (dock
error, colour mismatch) from warnings (overdue maintenance, a close colour
call), keeping its original `safe_to_print` / `reasons` fields. Since October
2026 it also checks nozzles (`layer_planner.check_nozzles`): the file's
`nozzle_diameter` per tool against what each toolhead reports, blocking a
mismatch and naming mixed layer heights; a printer that doesn't report its
nozzles is never guessed at.

Since December 2026 the verdict advises and the person decides. `print_gate.summary()` also returns `hard` (the
printer's own refusals: a print already running or paused, the printer in error) and `can_override`.
`start_print(..., confirmed=True, override=True)` passes every other blocking reason and the bed tick; `hard` always
stops it. Confirm Print shows **Print anyway** for a blocked verdict. The queue's automatic starts never override; a
person's Start next can. `attention.py` reads the pauses `print_preview.py` finds (each with its byte and time),
works out the minutes to the next one from `print_eta`'s byte-to-time track (`GET /api/print/next-stop`) and sends
one notification per stop ten minutes ahead, for real printers only.

### On the printer's own screen (`onprinter/`, `backend/on_printer.py`)
`onprinter/dvscreen/` is a separate standard-library program for the U1's 480 x 320 touchscreen: `canvas.py` (an
RGB buffer, blending, baked Inter bitmap fonts, PNG output), `device.py` (`/dev/fb0` by mmap, touch from
`/dev/input/event*`, the backlight), `moon.py` (Moonraker on 127.0.0.1:7125, `normalise()` into one plain state, the
pause scan), `errors.py` (codes from `backend/reference/` in plain words), `ui.py`, `ui_more.py`, `ui_style.py` and `ui_plus.py` (pages, overlays, Settings, mixing, the clock face, Make it yours, the queue, the note, the welcome; frosted panels in `glass.py` and soft shapes in `vec.py`; the eight looks of one shared colour set in
`looks.py`, drawn icons in `icons.py`, the start-up's 3D drawing of the U1 and its step-driven progress bar in `twin.py` and
`startup.py`, Filament, Temperatures, Calibrate and the Dashboard dials in `ui_tools.py`, the home lines in `phrases.py`, walls in `walls.py`, tunes in `sound.py`, slicer files and plates in
`filemeta.py`, the firmware in `firmware.py`, the colour checker in `colourcheck.py`; a new frame only when `view_key()` changes), `qr.py`, `settings.py` and `sim.py` (every page in every
look to PNG, for the tests and docs). `onprinter/scripts/` swaps it in with bind mounts (`start.sh`, `stop.sh`),
stands in for `/usr/bin/gui` with `gui-launcher.sh`, which draws nothing and starts Snapmaker's screen when
`/tmp/dejavu1-use-stock` exists or no keeper runs, and runs the screen itself under `screen-keeper.sh` (one keeper, one
copy: Snapmaker's screen on exit code 3, after three crashes in ten minutes, or when the screen stops; the screen holds
`/tmp/dejavu1-screen.lock`, stops an older copy before it draws and stops when its keeper ends) and installs
(`install.sh try|keep|remove`; the files arrive whole, each written beside the old one and swapped in).
`onprinter/install-from-computer.py` copies the files over `ssh`. With `DEJAVU_ON_PRINTER=1` the server adds the
printer itself once and answers `GET /api/on-printer` and `POST /api/on-printer/screen`. On a computer, the
Printer screen place (`frontend/screen-setup.js`, `#/screen`) asks `backend/screen_setup.py`: `GET /api/printer-screen`
for the four live checks (port 7125, port 22, the screen files, ssh), `POST /api/printer-screen/run` to start one step
(check, try, keep, off, remove) in the background with the password handed to ssh through an askpass helper and never
stored, `GET /api/printer-screen/job` for its stage and a percentage from real figures, and
`POST /api/printer-screen/forget-key` after a firmware update. `on_printer.open_installer()` (`POST
/api/on-printer/install`, this computer only) is the fallback: a terminal window where ssh asks for the password. `backend/screen_looks.py` is the look
maker: it imports `dvscreen` from `onprinter/`, checks a look with `looks.clean()`, draws previews with
`sim.preview_png()`, keeps up to 12 looks in `screen-looks/` in the data folder (on the printer, straight in the
screen's looks folder) and sends one with `moonraker_files.put_screen_look()` into `config/dejavu1/looks`.
`backend/screen_remote.py` (with `frontend/screen-remote.js`, the card in the Printer screen place) watches the screen
and picks its look: `moonraker_files.put_screen_ask()` writes `config/dejavu1/remote.json`, `onprinter/dvscreen/remote.py`
reads it in the screen's main loop and, while watched, writes `dejavu1-screen.png` and `dejavu1-screen.json` to
Moonraker's logs folder, which `screen_live_file()` reads back. The note's beat decides whether the picture is live.
Guide: `docs/on-printer.md`.

### Mixed-nozzle planner (`backend/layer_planner.py`)
A calculator behind `POST /api/tools/layer-plan`: each toolhead's nozzle and
preferred layer height in; the shared layer grid (the coarsest height every
preferred height is a whole multiple of, within 0.01 mm, or exactly in
"exact" mode), each head's real height and multiple, layer counts for a part
height, and Snapmaker's own U1 limits per nozzle (from Snapmaker/OrcaSlicer
`8931178`) out. The calculator finds the common grid; actual mixed-height
extrusions must be generated by a compatible slicer.
`farm.js` draws the result as a section view and keeps a browser copy of the
maths for the online demo.

### Finding printers (`backend/discovery.py`)
`POST /api/printers/discover` asks the network over multicast DNS
(`_snapmaker._tcp`, which u1-moonraker `a308cfa` announces with its address
in the TXT record, and stock `_moonraker._tcp`), then tries port 7125 on
every address of this computer's own private /24 (RFC 1918 ranges only).
Each hit is checked with `GET /server/info` and `/printer/objects/list`
(`print_task_config` marks a U1). `POST /api/printers/test` runs the same
check on one address, saying in words what's wrong. One search at a time.

### Automations
`automations.py` stores rules as JSON, validates each completely before
saving, fires on the edge (false → true) with a cooldown, and runs actions
on a worker thread so a slow network call never stalls the live feed.
Every run is logged with what actually happened. Rules made with demo data
on only watch simulated printers and label anything they send "[Demo
data]".

### Colours on four heads
`colour_map.py` reads which filaments a project uses: each object's and
part's `extruder` and the per-feature filament settings in
`Metadata/model_settings.config` (PrusaSlicer: `Slic3r_PE_model.config`),
height-range modifiers in `layer_config_ranges.xml`, and the paint on each
triangle (`paint_color`; PrusaSlicer `slic3rpe:mmu_segmentation`). Paint is a
string of hex digits read from the end, one 4-bit code each: a leaf holds its
state in the top two bits (3 means "the next digit holds state - 3"), any other
code splits the triangle into children that follow (OrcaSlicer
`TriangleSelector.cpp` serialize/deserialize, `97e6c71`). Only the states are
rewritten; splits are copied. The plan is a head per filament: unused ones are
dropped, four or fewer keep their own, more are merged by average OKLab distance
with a large penalty for mixing materials, or each goes to the nearest loaded
head. `head_fit` then rates each loaded head against each used colour in
OKLab bands (close up to 0.08, near up to 0.18, far beyond) and marks another
material; `_loaded_heads` in `app_part1.py` takes a head's colour from the
colour checker when it has a fresh, calibrated reading (never on demo data) and
says which source it used. Writing the plan cuts every per-filament list in `project_settings.config`
to the heads used (slot k is head k; an empty slot keeps filament 1's settings),
rebuilds the purge matrix from the largest member values and renumbers
`extruder`, `support_filament`, `wipe_tower_filament` and the `*_filament_id`
keys (legacy keys whose "1" meant "default" keep it). The converter runs it
first for a project with more than four filaments.

### More colours than heads
`colour_split.py` keeps every colour of a project with more than four instead of
merging them, in one of two ways. **Jobs:** whole objects are grouped into the
fewest sets of at most four colours (an exact search up to 14 objects, a greedy
one above), and each job is a copy of the project with the other objects' build
items marked `printable="0"` and its colours on the heads. **Hand swaps:** each
colour gets the height range it prints in (from the triangles it is painted on,
the parts and height ranges that use it, and the object's transform), widened by
the solid layers above and below it (top and bottom shell layers or thickness,
whichever is larger, plus one layer). Colours whose ranges do not overlap and
that share a material are chained onto one head, and each swap takes the chain
freed earliest, so swaps that can wait for each other share one pause. The copy
carries the plan in `Metadata/dejavu_hand_swaps.json`; `slicer_bridge` reads it
and, after the engine runs, puts `PAUSE` (the command Moonraker's pause button
runs) with a comment naming each swap before the first layer whose middle is above
the pause height. `print_preview` reads that comment so Confirm Print says what to
swap. `plate_project.build` refuses such a copy, because rebuilding its plate
would drop the plan.

### Conversion
`converter_3mf.py` rewrites only `Metadata/project_settings.config` of a
MakerWorld (Bambu Studio), NexPrint (Elegoo Slicer), OrcaSlicer or Orca-fork
project (Creality Print, QIDI Studio, Flashforge: recognised by their project
settings). A PrusaSlicer project keeps its own layout: Orca opens it with its
paint and per-object extruders and its own printer settings (`Plater.cpp`,
`En3mfType::From_Prusa`), so only its colours are fitted. It follows
Snapmaker Orca's own loader (`PresetBundle.cpp`, `Preset.cpp`
`load_external_preset`): `inherits_group` names Snapmaker's U1 profiles
and `different_settings_to_system` lists what the project keeps, so every
other printer setting - bed, start/end G-code, tool changes - comes from
Snapmaker's profile. Profile names come from Snapmaker's repository
(`resources/profiles/Snapmaker`). Not yet confirmed by opening the result
in Snapmaker Orca.

**Why it hasn't been opened in Orca yet.** We made one attempt to run
Snapmaker Orca headless in the build environment, and it was blocked. The
v2.4.0 release downloads can't be reached from there (GitHub answered 403 for
the release assets page). Building from source means first compiling
about 30 libraries Orca bundles (`deps/CMakeLists.txt`: Boost, wxWidgets,
OpenCASCADE, CGAL, OpenVDB, OpenCV and more; `build_linux.sh -d`), each
downloaded from its own site. That's far beyond the environment's
10-minute limit per command, and it wasn't attempted.

**What checks it instead.** `tests/test_converter_orca_rules.py` holds every
converted project to what Snapmaker Orca's loader actually reads, from its
source at commit `da53bc5` of
[Snapmaker/OrcaSlicer](https://github.com/Snapmaker/OrcaSlicer):
- values are strings or lists of strings (`Config.cpp`, `load_from_json`)
- the filament count is the length of `filament_colour`
- `inherits_group` and `different_settings_to_system` are exactly that count
  + 2 long: print profile first, then each filament, then the printer
  (`PresetBundle.cpp`, `load_config_file_config`)
- every profile named is a real Snapmaker profile that lists the chosen U1 as
  compatible
- every "kept" setting belongs to that kind of profile (`Preset.cpp`'s option
  lists)
- bed size and height match Snapmaker's U1 profile exactly

It runs on 13 kinds of project (both samples, 1 to 6 filaments, every nozzle
size, missing colours, unknown materials). Snapmaker's profile facts are
stored in `tests/fixtures/snapmaker_u1_profiles.json`, made by
`tools/snapshot_snapmaker_profiles.py`. Run that again when Snapmaker updates
its profiles. The check found one real bug, now fixed: a project with more
filament types than colours made Orca read a filament's name as the printer.
Missing colours are now filled with white, with a warning.

**Plates.** Bambu Studio, OrcaSlicer and Snapmaker Orca lay a project's
plates out on a grid: plate *i* sits at column `i % cols`, row `i // cols`,
`cols = ceil(sqrt(plate count))`, each plate the bed's size × 1.2 from the
last (`PartPlate.cpp`: `LOGICAL_PART_PLATE_GAP = 1/5`, `compute_shape_position`,
`compute_colum_count`; the plate size is the bed's extent in whole mm,
`Plater.cpp` `reset_size`). On opening a project Orca rebuilds which plate an
object is on from where the object is (`load_from_3mf_structure`: "we will
rebuild later"), not from the plate list in the file. A MakerWorld bed is
256 mm and the U1's 270 mm, so from plate 2 on, objects used to land between
plates or on the wrong one. `reposition_plates` now moves every object on a
plate by the same amount - to the same spot on the matching U1 plate,
centred the same way - keeping height, rotation, scale and spacing. Objects
are matched to plates the way Orca writes them (`model_settings.config`'s
`object_id` is the build item's `objectid`; `instance_id` counts that
object's build items in order, `bbs_3mf.cpp`). A plate whose objects can't
all be matched, or that straddles two grid cells, is left exactly as it was
and named in the report; an object whose centre would fall off the U1's bed
(a bigger source bed) is warned about. The grid format was checked in
Orca's source at commit `4996d50`. `tests/test_converter_3mf.py` checks the result against the grid
formula computed independently from the plate index.

**When it can't convert.** Every refusal carries a code (`CV-101`...), the
stage it failed at and what to try (`converter_3mf.ERRORS`), and the Files
view has a **Copy report** button that puts a plain-text report - file,
source program, profiles chosen, plates moved, warnings - on the clipboard
for a bug report. OrcaSlicer projects are accepted too: OrcaSlicer writes
the same project layout Snapmaker Orca reads.

### Skip one object (`exclude_object`)
When a print's objects are labelled - Snapmaker's U1 process profile turns
`exclude_object` on (`fdm_process_U1_common.json`), so Orca writes an
`EXCLUDE_OBJECT_DEFINE` per object - the Control tab shows them on a map of
the bed and lets one be skipped while the rest carry on. Klipper's status
fields (`objects` with name/center/polygon, `excluded_objects`,
`current_object`) and the `EXCLUDE_OBJECT NAME=` command were read from
`klippy/extras/exclude_object.py` in Snapmaker's u1-klipper fork. That
command accepts any name without complaint, so the dashboard checks first:
something is printing, the name is one the file defined, it isn't already
skipped, and it isn't the last object left (that's what Cancel is for). The
result is read back; anything short of the printer listing it as skipped is
reported as failed. The simulation reads the same labels from the file it
was started with (`gcode_tools.object_definition`), so the demo behaves like
the printer.

### Filament: the client also asks for it
A missed `print_task_config` notification must not leave stale filament
information indefinitely. The real client also asks for it directly every 30 s
(`MoonrakerPrinter._requery_filament`, `printer.objects.query`), so a
touchscreen change shows up even if no push arrives.

### Spoolman
`spoolman_bridge.py` imports the spools you track in
[Spoolman](https://github.com/Donkie/Spoolman) into the filament inventory
(Care tab → Import from Spoolman). `GET <base>/api/v1/spool` returns every
spool that isn't archived; colour comes from the filament's `color_hex`
(alpha dropped; the first of `multi_color_hexes` for multi-colour), grams
from `remaining_weight` (null when Spoolman doesn't know the starting
weight). Read from Spoolman's source (`spoolman/api/v1`, commit `d102f94`).
Each spool keeps its Spoolman id, so importing again updates it rather than
adding a duplicate, and spools added by hand are never touched. One way,
on request; nothing is written back to Spoolman.

### Smaller pieces
`fleet.py` (registered printers + the overview rows), `timelapse.py` (a
frame every two layers, simulated frames drawn as labelled SVG),
`handoff.py` ("continue on another device", memory only), and `camera.py`'s
MJPEG relay, which only ever passes on something that is actually a
camera stream. `webrtc_camera.py` (optional, off by default) passes the
browser's WebRTC offer to a go2rtc the user runs themselves
(`POST /api/webrtc?src=<stream>`, JSON offer → JSON answer, read from go2rtc's
`internal/webrtc/server.go`). It never imports or needs go2rtc: any failure
comes back in words, and the browser falls back to MJPEG. See
[low-latency-camera.md](low-latency-camera.md). `frontend/ar.js` is the "View
on your desk" AR preview: WebXR `immersive-ar` + `hit-test` on the same
geometry `DV3D.parseModel` produces, converted from mm (Z up) to metres
(Y up). See [ar-preview.md](ar-preview.md).

### Running the farm: fleet command center
`fleet.py` also operates printers as a group. `broadcast(action, printers,
params)` sends preheat / pause / resume / cancel / home to several printers
at once - in parallel (a thread pool), each inside its own
`use_printer()`, through `printer_control`'s per-printer functions, so
every existing check still applies. Each printer's outcome is its own row:
`done`, `refused` (the dashboard said no, e.g. nothing to pause),
`printer_failed` (the printer refused), `not_confirmed` (accepted, but the
state read back isn't what the action should leave - the same "expect"
check the single-printer buttons use: the state for pause / resume /
cancel, the target temperatures for preheat), or `not_connected` for
printers registered by address. The headline names every printer that failed.
Preheat values are validated once, before anything is sent.
`route_file()` puts a library file on another printer's queue - or moves
a waiting queue item, removing it from the first queue only once it's on
the second. `history(days, bucket)` sums each printer's
`get_print_history()` into counts, completion / failure / cancel rates
(`None`, not 0%, when there are no prints), grams (split by outcome, so
material spent on failed prints is visible) and hours, per day or week,
per printer and for the farm. A print counts in the day it ended, when
its outcome happened, so a failure just after midnight is today's.
Registered as the `fleet_command` module; broadcasting also needs
`printer_control` on, and routing needs `print_queue` on.

### Making new things: Photo-to-Print Studio
`frontend/studio.js` turns a photo into a colour-layered relief (the
"HueForge" technique) entirely in the browser: the photo is never
uploaded. Each filament colour is a partially translucent layer - a layer
of thickness *h* lets through `exp(-3h / TD)` of the light, Beer–Lambert
style, where TD (transmission distance) is the thickness that hides ~95% -
composited top-down in linear light. For every possible column height it
computes the colour that column shows; each pixel takes the height whose
colour is nearest the photo's in OKLab; where each colour starts is
optimised by coordinate descent over a sample of the image. The mesh is
one column per pixel joined into a single closed solid (walls split at
every height that meets them, so there are no T-junctions; checked by a
script that every edge is met equally from both sides and the volume is
exact). It previews through `DV3D.parseSTL` and `DV3D.Viewer` like any
other model - the viewer gained optional height bands so it can show which
filament prints where - and saves as a binary STL or a 3MF written by a
small built-in ZIP writer (deflated with the browser's `CompressionStream`
where available). The 3MF carries the tool changes in
`Metadata/custom_gcode_per_layer.xml`, in the layout OrcaSlicer's own
reader expects (`bbs_3mf.cpp`, type 2 = ToolChange); not yet confirmed by
opening one in Orca. `backend/photo_studio.py` is the server half: the
palette (your filament inventory's spools when that module is on, with an
*estimated* TD each, labelled as such; otherwise clearly-labelled
suggestions) and `save()`, which checks the model reads, fits the U1's
270 mm volume and isn't absurdly large, reads back the tool changes from a
3MF, and adds it to the file library with origin `studio`.

### Closing the loop: auto-print pipeline
`backend/slicer_bridge.py` slices STL / 3MF models with an OrcaSlicer the
user installed - off by default, never bundled, like go2rtc and
cloudflared. It runs Orca's command line with `subprocess`:
`--slice 0 --load-settings "machine.json;process.json" --load-filaments
"…" --outputdir <temp> model.stl`, which was read from Orca's source
(tag v2.3.2 and main, September 2026: `PrintConfig.cpp` for the options,
`OrcaSlicer.cpp` for `plate_<n>.gcode` and the Linux-only `result.json`,
`Utils.hpp` for the error codes). Preset files are checked before Orca
starts (`type` and `from`, which Orca's loader requires). Every run has a
hard time limit and is killed with its whole process group past it; its
result is judged by what came out - a G-code file that exists and has
printable layers - not by the exit code alone; failures come back in
words with the end of Orca's output; the Orca version is recorded in the
new file's note. The G-code joins the library with origin `sliced`; "slice
and queue" adds it to a printer's queue, where the Confirm Print gate
still decides whether it starts. Slicing runs as a background job (one at
a time) and publishes a `slicer` live event when it ends. For safety the
program path set from the dashboard must be named like Orca (this
dashboard has no login); `DEJAVU_SLICER_PATH` set by whoever starts the
server overrides it. Portable tests use a stand-in program. Real OrcaSlicer 2.4.2 on Linux now
slices bracket, multi-object, four-tool image, swatch and heightmap projects.
Printing on a real U1 is tested ([testing.md](testing.md)), and the Windows engine has sliced for real
(22 November 2026); a macOS engine run is not recorded yet.

`backend/slicer_profiles.py` discovers installed U1 presets and resolves parent
settings with cycle/size bounds. Native profiles retain printer/tool identity,
validate nozzle/material compatibility and expose grouped process/material settings. Current capable-engine height contracts and working-preset compatibility are described below.
`slicer-model.js` keeps the Slicer's models, their 12-number transforms, undo and the checks (over the edge, overhangs, a missing prime tower);
`slicer-scene.js` draws them on the U1's plate (`u1-plate.js`) and picks by colour on the graphics card.
`plate_project.py` streams source geometry, preserves 3MF parts and stores
original inputs plus editable state in saved projects.
`model_maker.py` creates four-tool image tiles, measured layer recipes and
closed brightness-based heightmaps, using only standard-library Python.
The G-code parser records requested speeds, feature labels and events, and
accounts for retraction debt before counting newly consumed filament.

### Testing it all: farm sandbox
`backend/sandbox.py` is a control panel on `mock_moonraker.py`'s demo
hooks, not a second simulator. `build_farm()` adds simulated printers
(some mid-print), `teardown()` removes them along with their queues,
maintenance logs and cached live state. A scenario is a list of timed
steps (`at_s`, a target - a printer, `all`, `random`, `random-printing`,
`random-idle` or `previous` - an event and its parameters); five presets
ship with it. The scenario clock moves while playing (a live-feed tick
listener, at the sandbox's speed) or in one jump with `step()`, which
drives `live_feed.tick()` itself in short slices, split at each step's
time - so events, automations, the queue, time-lapse and notifications
all happen when they would have in real time. Each step's outcome is
logged as what really happened (a jam aimed at an idle printer is logged
as refused) and published as a `sandbox` live event. Starting a print
goes through the Confirm Print gate exactly as the queue does. Demo only,
like every other demo hook.

### The AI assistant (`backend/ai_assistant.py`, `backend/ai_providers.py`, `backend/ai_vault.py`)

`ai_providers.py` reaches a model three ways: a subscription's own program (`claude -p` with its
tools switched off, or `codex exec -s read-only`, each run in an empty temporary folder), an API key
for one of 29 services, or a local address. Several can be connected at once. Two wire formats cover
every service: Anthropic's Messages API and chat completions. Model lists are read from the service
or program, newest first, and kept for six hours. `ai_vault.py` rests each key in the operating
system's store (Windows Data Protection, the macOS Keychain, the Secret Service keyring), reads it
back before the save counts, and falls back to an owner-only file in `<data>/ai_keys.json`. A key
never reaches the browser, is never followed through a redirect, and backups blank it.

`ai_assistant.py` keeps the model away from the printer. The model answers in text and may include
fenced `action` blocks of JSON that name a tool from `TOOLS`. The server parses them, checks each step
(`_check_allowed`: module switches, watch-only, the restart hold, a printer to talk to), decides
whether the owner must approve it (`_needs_yes`: by default only the steps in `HIGH_STAKES`), runs it through `printer_control`,
and sends the results back to the model for its next answer. Limits of its own sit on top: a 2 mm
floor above the bed, read-only typed G-code, 12 steps a request, 6 model rounds. `start_print` only
hands over to Confirm Print. A turn runs on its own thread; the browser polls
`/api/assistant/thread` and shows each step as it lands. `frontend/assistant.js` draws the panel and,
in the online demo, a scripted helper in place of a model. Guide: [AI assistant](ai-assistant.md).

### Tester mode (`backend/tester.py`, `backend/tester_report.py`, `backend/tester_study.py`, `frontend/tester.js`)

Tester mode keeps a record of how Deja Vu1 behaved while someone used it, so an outside tester can send one file
instead of writing everything down. It is the `tester` module. In the tester build it is always on (`TESTER_ALWAYS_ON` in
`backend/modules.py`: no switch on screen, and the server refuses to switch it off); starting with `DEJAVU_TESTER=0` keeps one
run out of the record, and every `/api/tester` route then answers 403, the browser records and sends nothing, and the server writes
nothing. With the flag False it is an optional setting again, off by default. It never records in the online demo.

The browser side (`tester.js`) watches screens, presses (how each was made, in order, timed to the next paint), switches and
list choices, shortcuts, requests (it wraps `fetch`), errors with the control pressed just before them, error toasts, the setup
and the tour, browser freezes over 200 ms, start-up timings, memory, the live link closing, and how many frames a second the
3D twin and the G-code preview draw. It sends batches of at most 400 events to `POST /api/tester/events`, which keeps only the
kinds and fields listed in `tester._BROWSER`. The server adds its own events: print starts, finishes and cancels, connects and
drops, refused commands, Confirm Print checks, slices, conversions, updates, slow answers and its own memory and processor use.
Everything is appended to JSON Lines files in `<data>/tester/`. Nothing is sent anywhere: the tester saves a zip and attaches it
to a message.

The questions (`backend/tester_study.py`, `backend/tester_questions.py`, `frontend/tester-study.js`): Tester mode records from the first
start and never stops, so there is no length to pick and no end date. The tester opens the 22 questions (nine sections, the same
words as the questions sheet) from Settings, Tester mode, whenever they like, and saves the report from the last step. Answers live
in `<data>/tester/study.json`, masked like everything else, and go into the report next to what the app recorded. A `study.json`
from the earlier 52-question build is set aside under `earlier_answers`, never shown under the new numbers.

Private details never reach the disk. `tester.mask()` replaces addresses, keys, Wi-Fi names, serial numbers, folders that
hold a user name and the names of files, printers and spools, in the browser's events and the server's own, and the
report builder masks again. A file appears as "file 3, .3mf, 2.4 MB".

`tester_report.py` reads the events once, streaming, and builds the totals for the Settings card, `report.json`
(`schema_version` 3), `report.html` (one page with no script that loads nothing from outside), `findings.md`, `events.jsonl` and a
README, packed into one zip. Both pages open with the same top (`tester_report_top.py`): a headline strip, then Fix first (at most
ten faults in Deja Vu1 itself, each with what happened, how often, the screen, the last presses before it and where to look in the
code), then the conditions around the app (printer off, network down, computer asleep), then the rest by part of the app. Requests
that waited at the same moment are one stall that names what the server was running; requests lost with the server are one finding
(`tester_report_part4.py`, which also holds the code pointers). A failed slice keeps the engine's whole output. When the raw events
would pass 20 MB it replaces the oldest routine ones with one line per day and control, keeps every error, slow action, note and
printer event, counts before it thins, and says so in the report.
`tools/tester-reports.py` combines several zips into totals, the combined fix-first list (each fix with how many testers hit it) and every written answer;
`tools/tester-walk.js` walks the feature in a real browser and measures what recording costs.

### `backend/led_status.py` / `backend/color_check.py`
The rings show their intended states without a hardware driver. The colour checker compares demo
colours; real printers read observations from `companion_sensor.py`, whose versioned API binds a
device/channel/sensor identity to one head on one printer. Assignments persist; observations do
not. Capture and monotonic receipt age expire samples at 30 seconds; missing, uncalibrated and
low-quality readings have no current colour. Raw values and companion-reported calibration stay
available for diagnosis. `sensor_calibration.py` turns raw counts into a colour from a white reference (and an
optional dark one) recorded in the sensor's housing, for the AS7341 and the TCS34725; a replaced chip, a moved
channel or a removed assignment drops that head's calibration, and a colour the companion reports itself stays
as it sent it. Confirm Print shows the sensor's reading beside the file's colour and the printer's report
(`color_check.evidence` and `advice`): a disagreement adds a warning and never a block, and a start that goes
ahead against it is recorded in `colour_overrides.json`. Without an assigned
sensor, a real printer reports "no sensor fitted" and never uses the demo reading. The colour
checker's design (a TCS34725 or AS7341 sensor in a dark block at each rear
filament inlet, read by a Pico W over Wi-Fi) and its planned behaviour are in
`hardware-modules.md`, Module 3.

### `backend/app.py`
The web server, built on Python's standard-library `http.server`. Serves the
frontend folder as static files and answers `/api/*` with JSON. Every route
that reads printer data checks its module's on/off state before checking
the connection; every route that reads the dashboard's own settings checks
only its module state. No framework, so there is nothing to install.

### `frontend/`
Twelve page, script and style files, the app icons and `manifest.webmanifest`, and three folders. The twelve are `index.html`, `style.css` and `app.js`
(the original dashboard and the shared helpers the other scripts use; since 18 November 2026 it is seven files of
one area each, `app.js` to `app-start.js`, and the games are their own seven `games*.js` files loaded on demand), `workshop.css` and `workshop.js` (live connection, fleet, the
"Needs you" list, files, automations, phone layout, Liquid Glass 2.0),
`viewer3d.js` (the STL / 3MF parsers and the WebGL renderer), `ar.js`
(the WebXR "view on your desk" preview), `studio.js` (the Photo-to-Print
Studio), `farm.js` + `farm.css` (fleet command center, fleet history, farm
sandbox, auto-print pipeline), `theme.css` (the "Layer lines" design layer, with
`theme-screens.css` and `theme-shell.css` after it, loaded last; also the only stylesheet for the "Needs you" card) and
`welcome.html` (the product page a static host shows instead of the
dashboard). `fonts/` holds the three bundled typefaces with their SIL Open
Font License files, `img/` the product page's screenshots, taken from the
simulated farm, and `demo/` the recording the online demo replays. `workshop.js` tells the
newer files what happens through window events - `dv-tab`, `dv-refresh`,
`dv-fleet`, `dv-live-event`, `dv-model-open` - rather than them reaching
into its internals. `i18n.js` and the `strings/` folder (the English list of every text, one file per translated language and the language list; `tools/i18n.py` writes them,
[translating.md](translating.md) says how) put another language's words where the English text appears. No framework, no build
step, and nothing fetched from any external host: no webfonts, no CDN. The
dashboard runs fully offline, including phone pairing, which talks
directly to this server over the local network.

**No server behind the pages.** The pages can be served without
`backend/app.py` (the public Cloudflare link publishes `frontend/` alone as
static files). `app.js` asks `/api/health` once before any other request;
a network error, a 404 or a non-JSON answer means the server isn't there.
Then `getJSON` / `postJSON` stop sending requests and answer at once with
`{server_missing: true, connected: false}`, `showServerMissing()` shows
the banner, switches Demo data off (the remembered choice is kept), and
gives every card without `data-browser-only` a one-line "needs the Deja Vu1
server" note in place of its body. The browser-only parts: the Studio
(built-in palette, download instead of save), local G-code / STL / 3MF
viewing (`DV3D.parseGcode` in `viewer3d.js` reads the toolpath in the
browser - moves, arcs, G92, T0–T3; its footprint includes every extrusion,
where the server's pre-flight leaves out-of-bounds points out of the
footprint and reports them instead), AR, the games and the preferences.

**The online demo.** Where `frontend/demo/recording.json` exists (it's
published with the pages), that same "no server" check loads it instead of
showing the banner, and the dashboard plays the simulated farm from it.
`tools/online-demo/record.py` makes it: the real server, run in a temporary
data folder with every module on and the sample files added, asked every
GET route for each of the three simulated printers (each distinct answer
stored once, looked up by path plus sorted parameters, leaving out `demo`,
`since`, `v`, `t`, `_` and `device`), then 150 one-second frames of the
live feed (`/api/live/snapshot` per printer and `/api/fleet`) with a
sandbox jam at 75 s, plus the sample files themselves. In the page,
`startTour()` replaces `window.fetch` for `/api/` addresses only: GETs are
answered from the recording, the live routes from the frame for the
current second (looping, with replayed events given fresh ids and times),
`/api/files/raw` and `/api/files/lines` from the saved files, and the
mixed-nozzle planner by `planLayers()` in `farm.js`, a line-for-line copy of
`layer_planner.plan()` that `tests/test_layer_planner.py` checks against the
Python on 409 inputs. The demo has its own small slicer (`demo-slicer-worker.js`,
in the browser, labelled "Not for printing" in every file), the printer screen's own
pages to press (`demo-screen.js`, recorded by `tools/online-demo/record_screen.py`)
and rules that run on the practice printers. Every other POST answers 409 with
"Not in the online demo...". Workshop's live connection uses its polling path (no WebSocket to
open) and its badge reads "Recording". Demo data is forced on and locked.
`tests/test_online_demo.py` fails when a GET route is missing from the
recording, or when anything in it isn't simulated.

**Honest commands.** Every control button goes through one function
(`runCommand` in `app.js`): it shows "Pausing…" at once, sends the command,
and then shows only what the printer reports back - or the failure, in
words. The UI never switches to "Paused" because a button was pressed.

**The digital twin is a drawing.** `renderTwin`/`drawTwin` in `workshop.js`
project real millimetres (X right, Y back, Z up) onto an SVG sized in CSS
pixels, so the labels stay readable on a phone. The bed drops as Z rises
(the U1's bed rides a timing belt, per Snapmaker's wiki), the 270 mm build
volume is a dash-dot envelope, the parts are the file's own
`exclude_object` outlines extruded from the bed to the nozzle, and the four
docks sit on the rear beam. Klipper keeps each dock's exact position in the
printer's config, not in anything Moonraker reports, so the docks are spread
evenly: right side and order, approximate spacing. Redraws are coalesced and
capped at about 30 a second, and only the moving labels are touched.

**Smooth, not snapping.** Continuous visuals (the digital twin's toolhead,
the progress rings, the status strip's bar, the gauge needle) ease toward each new reading with the
same easing Block World uses for movement - each frame closes a fixed
fraction (0.18) of the gap - made frame-rate independent.

**Phones.** Below 720 px wide the top tab bar is replaced by a bottom
navigation bar and a quick-action dock (Pause/Resume, Hold-to-cancel, Start
next). Hold-to-cancel uses `touch-action: none` and releases on
`pointerup` / `pointercancel` anywhere on the page, so a finger sliding off
the button can never leave a hold running. While the quick actions show,
their top line carries the print's progress, so the floating print pill
isn't stacked on top as a second pane of glass. The pill (when it does
show) moves into the dock's own column (`initDockStack`), so it sits
above it by its real height, and the page's bottom padding follows that
height. The "continue here" offer is no longer a row of its own: it is one
message in the notification orb with an Open here button (`checkHandoff`).
The floating dock (`strip.js`, `#strip`) sits above the
dock at the right: the notification orb and Ask. Halt is not in it:
it sits on the Printer screen (`cockpit.js`).

Since 21 November the frame is glass over one room: controls and navigation are clear glass, panels are a frosted material, and everything sits over a neutral field
with a faint grid and the loaded filaments' colours (`frontend/glass.css`). One set of rules (`frontend/text.css`, `frontend/text.js`) decides what text does when it does
not fit, and `tools/text-audit.js` checks every screen against very long names. The Printer screen is one room: the 3D scene fills the window and the readings sit on the
machine. `.claude/rules/frontend.md` has the details.

The visual treatment is Apple Liquid Glass, built from five layers: a
backdrop blur, edge refraction via an SVG displacement filter, a specular
highlight that tracks the pointer, a thin bright rim, and an elevation
shadow. Only Chromium applies an SVG filter inside `backdrop-filter`; Safari
and Firefox drop that one declaration and keep the plain blur, which still
looks correct.

That full material is used on the navigation and floating layer only: the
sidebar, floating dock, phone dock, menus, sheets and dialogs, which are what content scrolls under. Content cards keep the
tint, highlight, rim and shadow but have no `backdrop-filter`: behind them
is only the background glow, so a blur there is invisible but is still
re-run every frame. The background glows themselves are still, many-stop
radial gradients rather than an animated `blur(120px)`, because everything
glass above them has to look through them.

Repeated elements - task rows, module rows, stat tiles - deliberately share
one glass surface with plain dividers rather than each getting its own
`backdrop-filter`. One blurred region per row is both slower and the most
common tell of imitation glass; a real pane of glass can't cleanly sample
another pane of glass sitting right next to it either.

`prefers-reduced-transparency`, `prefers-reduced-motion`, and
`prefers-contrast` are all handled: the first two drop the blur and the
animation, the third swaps in solid panels with real borders.

**Liquid Glass 2.0** adds: spring-driven *morphing* (a glass sheet deforms
from one element into another, animating position, size, corner radius and
the displacement filter's strength together); *ambient* motion (on the
two hero surfaces, the live print pill and the digital twin, the highlight
drifts at rest - animated on the highlight layer itself with non-inheriting
properties, so it never restyles what's inside the panel; they also refract
a little harder); *depth* (dialogs use a deeper displacement filter, so glass
under glass bends more than the background); and *tint* (panels take a
colour from what they're about - filament, printer state, verdict).

Nine tabs hold everything, and every one is always showing: Fleet (with
the farm sandbox at the bottom), Overview, Control, Files (with Auto-print),
Photo studio, Automations, Care (maintenance, then filament & colour),
Settings (modules & devices) and Games. The folded-in sections keep their
own ids (`tab-sandbox`, `tab-autoprint`, `tab-filament`, class `tab-sub`);
their old tab names still work in `showTab()`, opening the parent tab and
scrolling to the section. The labels fit one line on a laptop; on a
narrower screen the bar wraps to a second row rather than hiding a tab.
On a phone the bottom bar holds Overview, Printer, Slicer and Files, and More
opens the other seven places. The floating dock stays visible on every
place, mid-game included, with the orb at its right; Halt is on the Printer screen only. The printer row in the
sidebar opens a list of printers; choosing one there keeps you where you
are. That list is a small glass menu that live updates never re-render, so
a refresh can't close it under the pointer.

**Accent colour.** Blue by default; Settings > Look switches it.
Each choice in `ACCENTS` (app.js) sets `--accent`, `--accent-light`,
`--on-accent` (text on an accent fill) and `--accent-text` together, each
pair measured for WCAG AA. Only a colour someone picks is remembered.

**Colour for text.** `--accent`, `--ok`, `--warn` and `--bad` are for fills,
dots, bars and borders; as small text they fall below WCAG's 4.5:1 (the
old orange measured about 2.4:1). Text uses `--accent-text`, `--ok-text`,
`--warn-text` and `--bad-text`, each measured at 4.7:1 or better on white,
on the page background and on the pale tint of its own colour that badges
sit on.

**Switched-off modules.** A panel whose module is off says so the same way
everywhere (`moduleDisabledEmpty`), with a Turn on button. Controls that
belong to a module carry `data-module-body="<id>"` and hide while it is
off; a `data-module-off="<id>"` slot shows the off state in their place.
Settings fields have visible labels (`.field`), because a placeholder
disappears the moment the box holds a value.

The Block World game (its code is in `games-v2.js`, though it isn't in the
current game picker) generalizes the same rotate-by-negative-yaw-
around-the-camera trick Echo Maze uses for its room-to-room turns, extended
from 90-degree snaps to continuous free movement:
`world.transform = rotateZ(-yaw) translate3d(-px, -py, 0)`. The translate
runs first (recentring the world on the player), then the rotate turns that
around the now-centered camera - so the terrain slides and spins past
naturally as the player walks and turns, all still plain CSS 3D transforms
with no canvas or WebGL.

Each terrain tile is one flat top face, positioned with real elevation via
`translateZ`, plus a real rotated CSS side face - `rotateX(90deg)` for a
north/south-facing wall, `rotateY(90deg)` for east/west - but only toward a
neighboring tile that's actually lower. That mirrors the face-culling a
real voxel engine does (never draw a face nothing will occlude), done by
hand for the ~80 tiles in one chunk instead of by a renderer. The chunk
itself comes from a small deterministic pseudo-noise function (a few
out-of-phase sine/cosine waves, not real Perlin noise) seeded per level, so
each level is a fresh but reproducible-looking chunk. Player-built blocks
reuse the exact same tile-rendering function with all four neighbor heights
fixed at 0, so a placed block always gets all four side faces - free-
standing, unlike terrain tiles that lean on their neighbors.

## API

See the docstring at the top of `backend/app.py` for the full, current route
list - it's kept there rather than duplicated here so it can't drift out of
sync with the code.

### No printer, no figures

With no printer connected, every route that reads *printer* data returns
exactly this and nothing else:

```json
{"connected": false, "demo": false}
```

Adding `?demo=1` opts in to simulated data explicitly - what the dashboard's
"Demo data" switch sends. Everything returned that way is flagged
`"demo": true`. This gate is enforced in the server, not hidden in CSS -
`curl` gets the same answer the browser does.

Routes that read the dashboard's *own* settings (modules, pairing,
notification preferences, filament inventory) are never gated by
connection/demo - only by their own module's on/off state, since they
aren't printer figures and work the same with or without a printer.

## Storage

Plain JSON files under `backend/data/` - maintenance logs (one per
printer), module toggles, filament inventory, notification settings and
queue, paired devices, registered printers, automation rules and their log,
the print queue, camera settings - plus the file library
(`backend/data/files/`), thumbnails and time-lapse frames. No
database to install; each is created on first use and regenerated if
deleted. The whole directory is gitignored, so a fresh clone always starts
from the same seeded demo state.

## Connecting a real printer

Done: add it under **Printers → Add a printer**. See
[real-printer.md](real-printer.md).

For the hardware modules, the LED driver and the companion firmware remain to build. The
[colour-sensor API](colour-sensor-api.md) defines ingestion, identity and calibration; it does not
provide a physical sensor driver or establish colour accuracy.

## Testing

The current test total is recorded in `slicer-workspace-validation.md`, using Python's built-in `unittest`:

```
python3 -m unittest discover tests
```

One test file per backend module (`test_maintenance.py`,
`test_printer_control.py`, `test_notifications.py`, `test_filament_inventory.py`,
`test_comparison.py`, `test_sanity_check.py`, `test_support_modules.py`,
`test_modules_registry.py`, `test_cost_calculator.py`, `test_bridges.py`
(WLED + Home Assistant, pointed at unreachable addresses to confirm they
fail cleanly rather than hang or raise), plus the original `test_modules.py`
for the LED and colour-check placeholders), and `test_api.py` starting the
real server on a spare port to test what a browser would actually receive -
module gating, connection gating, and the no-printer-no-figures rule.

The newer modules follow the same one-file-per-module pattern:
`test_mock_moonraker.py`, `test_websocket.py` (the RFC 6455 handshake
example, framing, and a real socket client against `/api/live`),
`test_live_feed.py`, `test_gcode_tools.py`, `test_mesh_tools.py`,
`test_converter_3mf.py`, `test_file_library.py`, `test_print_gate.py`
(including the start-print interlock), `test_print_queue.py`,
`test_automations.py`, `test_fleet.py`, `test_timelapse.py`,
`test_handoff.py`, `test_camera_stream.py` (a local fake MJPEG camera), and
`test_api_features.py` for the new routes - including the automation demo
path end to end, a forced printer failure reported as a failure, and
commands from another website being refused.

The four flagship features follow it too: `test_fleet_command.py`
(partial broadcasts name each failure, printer failures vs. refusals, a
dropped link, routing and moving queue items, history totals matching the
raw history), `test_photo_studio.py`, `test_slicer_bridge.py` (a stand-in
"orca-slicer" that can succeed, fail with an Orca error code, crash, hang
past the time limit, or write nothing, an empty file or one with no
printable layers - each must end in a worded failure with nothing added to
the library), `test_sandbox.py` (scenarios fire in order at their time, the
live feed sees the failures they cause, starts go through Confirm Print),
the sandbox hooks in `test_mock_moonraker.py`, and `test_api_flagship.py`
for their routes, module switches and the no-printer-no-figures rule. The
studio's mesh builder was checked separately in Node (every edge met
equally from both sides, exact volume), outside the stdlib test suite.

The real-hardware pass added `test_moonraker_client.py` (the client against
`fake_moonraker.py` over real sockets, and every network failure ending in
words), `test_real_printer.py` (the whole dashboard with a printer added
through the API: every printer route, printing from the library, the
finish summary and spool deduction, and demo and real kept apart),
`test_outbound.py` (WLED, Home Assistant and the notification services
against stand-ins built from their source), `test_concurrency.py` (slow
printers on real threads: the queue never freezes, two devices never start
two prints, a move is all-or-nothing), and hostile-input cases in
`test_gcode_tools.py` and `test_mesh_tools.py`.

The browser side was checked by driving the real dashboard in headless
Chromium (Playwright) at desktop and phone sizes, with touch input for the
hold-to-cancel control. Those scripts aren't part of this repository's test
suite, which stays dependency-free.

## Launch-readiness additions

`backend/app_updates.py` checks a fixed GitHub release endpoint, verifies the
release asset digest and stages only allowlisted application files. `start.py`
supervises the server, applies staged files after shutdown, checks the new
child's version and process ID, and restores prior files on failed startup.
The default and custom data directories are excluded. See `releasing.md` for
release limitations; no native installer or data migration is included.

`backend/stock_camera.py` owns a separate authenticated WebSocket monitor for
each selected real printer. It starts/renews `camera.start_monitor`, reads the
stock JPEG endpoint, bounds response size and closes idle sessions. The gateway
returns a labelled SVG for demo mode, and the normal no-data response without
a connected printer or demo. Time-lapse requests that printer’s camera in a
bounded worker, rejects stale-session replies and records failures. The optional
manual MJPEG relay remains a separate configured source. The camera and time-lapses have been used on a
real U1 with stock firmware.

`frontend/launchpad.js` provides setup, browser-only names, feature navigation
and app update UI. The name never enters an API payload. `frontend/sw.js` caches
only the offline explanation; API requests and app navigation stay network-only.
A secure browser context is required for service-worker registration.

The native plate workspace keeps source meshes and separate transforms, supports
multiple objects and arbitrary angles, and delegates bounded contact/measurement
checks to a browser worker. 3MF save-as keeps source parts and original inputs;
STL remains shape-only. Tool paint on generated projects survives a real-engine
round trip. Generated layer contracts reject changes that would invalidate colour
recipes. G-code layer records follow file order rather than assuming height only
rises. See `slicing-and-models.md` for the workflow and remaining format limits.


## Checks after the start, and when a print stops

`backend/layer_watch.py` waits for the end of layer one on a real printer and asks `backend/layer_check.py`, which compares the camera's
picture with where the G-code puts each colour (`docs/layer-check.md`).

`backend/black_box.py` keeps a short rolling record of readings and small camera pictures for each printing machine. A pause, a failure, a
cancel or a reported problem closes it into a recording in the data folder: 45 seconds before, 20 after. The newest 12 stay, plus the
ones you keep. `frontend/black-box.js` plays one, and `/api/blackbox/share` draws it as one web page with nothing outside itself.

`backend/finish_print.py` holds no state and touches no printer: `scan()` reads a sliced file's layers, `make()` returns a new file from a
chosen layer on, moved down to the plate, with each head's temperature, pull-back, fan, pressure advance and speed limits as they stood there. It
raises `ValueError`, in words for the person, for a file it cannot do this to. `backend/finish_job.py` finds the file, runs that as a
background job and saves the result in the library, where Confirm Print checks it like any other file.

`backend/print_ahead.py` gives Confirm Print the layer a short spool runs dry on and the pairs of colours that look alike.

`backend/terminal.py` (`start.py --terminal`) and `backend/mcp_server.py` (`start.py --mcp`) are separate programs. Both talk to the running
server on `127.0.0.1` through its public routes, so every check that guards a browser guards them too. The AI connection also passes
`backend/ai_bridge.py`, which decides what an outside AI app may ask. `backend/radio.py` searches a station directory; the browser plays
the sound (`frontend/sounds.js`).

## Slicing and isolated recovery

The Slicer (`slicer*.js`) keeps one settings store, the working profile (`slicer_working.py`), which the dock's printer, heads and process
blocks and the full settings sheet all write to. Edits invalidate the Preview. Engine jobs are scoped to their captured printer, bounded,
cancellable as process groups and checked before an atomic queue handoff.

`slicing_contract.py` validates conservative exact physical-head heights. The
bridge checks help/exported option schema and executable identity, writes
private working presets and passes the actual heights to a capable external
engine. It computes labelled deposition evidence from output coordinates and
extrusion, excluding travel/retraction recovery. Bridge strands and first-layer
exceptions remain visible. This does not implement a new slicing engine.

`project_plates.py` selects build instances and moves one documented plate back
to its own origin, preserving model XML namespace spelling and original input.
It validates source preset slot counts before running the engine. Only the
source identity arrays are reconciled with an explicit CLI profile, in temporary
input; per-part settings, geometry and paint are retained.

`backup.py` snapshots regular app data with sizes/checksums and redacts connection
secrets in JSON. Restore validates the entire archive before writing, prepares a
new recovery directory, remaps internal preset paths and publishes it by directory
rename. Failure removes only that new staging directory. Existing app data is
never replaced. Separate launchers select the restored data directory; automatic
modules and queue advancement are disabled pending review. Engine installations,
external exported presets and printer configuration remain external resources.
