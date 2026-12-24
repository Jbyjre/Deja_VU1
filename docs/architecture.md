# Architecture

This is the long version, for someone who wants to change the code. [How it works](technical-overview.md) has the same
thing on one page, and [the code map](ai/generated/code-map.md) lists every file with one line about it.

## Overview

Deja Vu1 is one web application made of 36 modules, and you can switch most of them off. It reads a printer's state from Moonraker
over a single connection per printer, keeps a live copy in memory, and serves a dashboard that shows it. It also keeps
things that aren't printer data at all: your settings, spools, files, notification choices and automation rules.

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

### Where printer data comes from

Only `mock_moonraker.py`, and `moonraker_client.py` behind it, know where printer data comes from. Every other module
asks for the history, the live state or the update status and gets a plain Python dictionary. None of them has a URL in it
or knows what a Moonraker message looks like.

That's why adding a real printer didn't change the maintenance logic, the controls or the colour comparison.
`moonraker_client.py` turns Moonraker's replies into the dictionaries the simulation had always returned. It's also why
you can work on the whole project on a laptop without a printer.

Modules that keep the dashboard's own settings (`modules.py`, `pairing.py`, `access_log.py`, `filament_inventory.py`,
`notifications.py`) skip all this and read and write their own JSON files.

### Which printer?

`mock_moonraker.py` holds a small fleet of simulated printers and the real ones you add by address. A call answers for
the default printer (the first real one, or else the first simulated one), unless the caller is inside
`with mock_moonraker.use_printer("u1-studio"):`. The web server wraps every request in that, from the request's
`?printer=`, so a module works for any printer without knowing about it. Maintenance logs are kept per printer. The
first printer keeps the original file name, so an old log carries over.

### Live updates

`live_feed.py` runs one background thread. Every 250 ms (Klipper's own `SUBSCRIPTION_REFRESH_TIME` in
`klippy/webhooks.py`, so no dashboard can see fresher data) it steps each simulated printer forward, stores a numbered
snapshot and wakes every waiting WebSocket. It also notices changes such as started, paused, finished and failed, and
turns them into numbered events. Those drive the automations, the time-lapse frames, the queue and the summary after a
print.

A real printer isn't stepped. Its own connection thread keeps Moonraker's WebSocket open and merges each
`notify_status_update` into its copy, and the tick reads that copy from memory, so a slow or lost printer can't stall
the feed. If one printer's step fails it's logged and skipped, and the others still update.

A press on Pause or Start doesn't wait for the next tick. The server sends the command, reads the printer back, answers
with that state and pushes it to the other open dashboards.

If a WebSocket can't be opened, the browser asks `/api/live/snapshot` and `/api/live/events` once a second, and its
badge says "Polling 1 s" instead of "Live".

## The server

### Simulated printers (`backend/mock_moonraker.py`)

It pretends to be Moonraker: 38 print jobs spread over about two months, live state you can change, a log of the commands
sent to it and a made-up update status. The history uses a fixed random seed, so it's the same on every run. Live state is
an object in memory, so a pause or a new temperature changes what `get_printer_state()` returns next, and a restart of the
server forgets it, as a power cycle would.

| Function | Real Moonraker endpoint |
|---|---|
| `get_print_history()` | `GET /server/history/list` |
| `get_printer_state()` | `GET /printer/objects/query` |
| `pause_print()` / `resume_print()` / `cancel_print()` | `POST /printer/print/{pause,resume,cancel}` |
| `set_target_temperature()` / `home_axes()` / `run_gcode()` | `POST /printer/gcode/script` |
| `get_update_status()` | `GET /machine/update/status` |
| `get_current_job_requirements()` | G-code file metadata |
| `upload_file()` / `start_print()` | `POST /server/files/upload`, `POST /printer/print/start` |
| `advance()` | one 250 ms step, in place of `printer.objects.subscribe` updates |

For a printer added by address, each of these goes to `moonraker_client.MoonrakerPrinter` instead.

The simulated printers have extra hooks for tests, the demo and the practice farm. `fail_next(action)` makes the next
command fail the way a refusing printer would (a `PrinterCommandError`, which the API reports as a 502 with the reason),
and `set_time_scale()` runs time faster. For the farm there's `add_printer()` and `remove_printer()` (up to 24 more; the
three built-in ones stay), and the faults a farm runs into:

- `inject_jam()` and `inject_heater_fault()` stop the print in error. The heater one uses Klipper's wording.
- `inject_runout()` makes the dock report an error, and pauses the print if that head was printing.
- `load_filament()` swaps a spool, right or wrong. `clear_error()` is a firmware restart.
- `add_wear()` adds finished print hours to the history, so maintenance comes due by its own counting.
- `set_link()` drops the network. Commands fail, readers get the last state marked `link_lost`, and the print goes on
  behind it, as it does when the Wi-Fi goes.

All of these refuse a real printer, and the API offers them only on a demo request and while no real printer is connected.

### Real printers (`backend/moonraker_client.py`)

There's one `MoonrakerPrinter` for each printer added by address. It keeps a WebSocket open (JSON-RPC: identify,
`server.info`, `printer.objects.list`, `printer.objects.subscribe`), merges partial updates into its copy, subscribes again
after a Klipper restart, pings every 15 s and reconnects after 1 s, then doubling, up to 10 s apart. History and file
metadata come over HTTP on a worker thread, so nobody waits for the network to read them. Commands go over HTTP too. Each is
checked against a fresh reading first, and afterwards the printer is read until it reports the change, or the caller is told
that it didn't. The Details panel shows a log of every exchange (`GET /api/printers/diagnostics`).

`print_task_config`, which says what filament each head holds, is also asked for every 30 s, in case a push went missing
after a change on the touchscreen.

I wrote it from the source of Moonraker, Klipper and Snapmaker's U1 firmware. [Connecting a real printer](real-printer.md)
says what was read. `tests/fake_moonraker.py` is a stand-in built from the same source, separate from the simulation: real
HTTP and WebSocket, partial updates, a `RESUME` that takes effect a moment later, the U1's refusals that arrive as a 200
with an error inside, uploads checked by checksum and a history in pages of 50.

Demo and real data don't mix. A real printer without a live link answers "not connected" even with demo data on. The list
of printers shows simulated ones only on a demo request, "all printers" means the real ones (or, with demo data on, the
simulated ones), the practice farm can't aim at a real printer, and each live message names its printer.

### Finding printers (`backend/discovery.py`)

`POST /api/printers/discover` asks the network over multicast DNS (`_snapmaker._tcp`, which u1-moonraker `a308cfa`
announces with its address in the TXT record, and the stock `_moonraker._tcp`) and then tries port 7125 on every address of
this computer's own private /24. Each hit is checked with `GET /server/info` and `/printer/objects/list`, where
`print_task_config` gives a U1 away. `POST /api/printers/test` runs the same check on one address and says what's wrong.

### The modules (`backend/modules.py`)

This is the list of features and whether each is on. Switching one off makes its routes answer `403` with
`{"module_disabled": true}`. The code stays loaded. It isn't a plugin system: [plugins](plugins.md) are separate and can't
run code on the server.

`GET /api/modules` also says which module owns each GET route (`app_shared.module_routes()`, from the same tables the check
reads). The browser uses that to leave a switched-off module alone, because every 403 would show up as an error in the
browser's console. It reads the list again at least every 20 s, so a switch made on another device is noticed.

A few modules worth knowing about:

- `maintenance.py` and `printer_control.py` only need a Moonraker connection. `printer_control` refuses to home during a
  print, because a real `G28` would drive the head through it, and starts one print at a time per printer.
- `comparison.py` finds past failures that look like this one. `sanity_check.py` puts maintenance, the dock lights and the
  colour check into one verdict. `cost_calculator.py` prices filament and electricity, and says so when a print is still
  running and the grams are an estimate.
- `notifications.py` sends failures straight away and holds successes back during quiet hours. The live feed sends those
  when the quiet hours end, and keeps them if they can't be delivered.
- `pairing.py` pairs a device by one-time code. [Security](security.md) says what that does and doesn't protect.
- `wled_bridge.py` sets the colours of a WLED strip and `home_assistant_bridge.py` publishes the printer as REST sensors.
  Both go through `outbound.py`, like the ntfy, Discord and Telegram messages, and it turns every network failure into a
  sentence, so a wrong address there doesn't take the dashboard down. I checked each against the service's own source:
  WLED ignores a segment it doesn't have unless the request says where it ends (`wled00/json.cpp`), Home Assistant refuses a
  state over 255 characters (`MAX_LENGTH_STATE_STATE`), and Discord's webhook drops a message silently without `wait=true`.
- `spoolman_bridge.py` imports spools from [Spoolman](https://github.com/Donkie/Spoolman) (`GET <base>/api/v1/spool`, read
  from its source at `d102f94`). Each spool keeps its Spoolman id, so importing again updates it, and spools you added by
  hand stay as they are. Nothing is written back.
- `webrtc_camera.py` passes the browser's WebRTC offer to a go2rtc you run yourself. Without one the camera uses MJPEG
  ([low-latency camera](low-latency-camera.md)).
- `stock_camera.py` keeps a second WebSocket per printer to start and renew `camera.start_monitor`, reads the JPEG the
  stock firmware offers, limits its size and closes the session when nobody is watching.

### The web server (`backend/app.py`)

It's built on Python's `http.server`: the files in `frontend/`, JSON under `/api/`, and a WebSocket at `/api/live`.
`app_get.py` and `app_post.py` hold the answers, and `app_shared.py` what both need. A route that reads printer data checks
its module's switch and then the connection. A route that reads the dashboard's own settings only checks the switch.
[The web API](api.md) lists the addresses.

With no printer connected, every route that reads printer data returns this and nothing else:

```json
{"connected": false, "demo": false}
```

`?demo=1` asks for simulated data, which is what the "Demo data" switch sends, and everything that comes back is marked
`"demo": true`. The server enforces this, so `curl` gets the same answer as the browser.

## Files and G-code

### Reading a file

`file_library.py` keeps G-code, 3MF and STL files under `backend/data/files/`, with cached summaries and thumbnails. A
library folder is only a name on each file: the files stay flat on disk, and `file_folders.json` holds the names, so an
empty folder survives and deleting a folder keeps its files.

`gcode_tools.py` goes through a G-code file once, move by move, and produces the metadata, the check before a print, a
toolpath for the viewer and small checked edits. It reads every line the way Klipper will, so a file can't hide an unsafe
move in a form the checker skips and the printer runs:

- lines split at `\n` only (`virtual_sdcard.py`)
- Klipper's own word rules (`gcode.py`): upper case, words that run together, a leading `N` number skipped, comments only
  after `;`
- relative extrusion under `M83` or `G91` (`gcode_move.py`)
- arcs followed along their curve with the rules of the U1's `gcode_arcs.py`

The result is kept per version of the file (size and modification time).

`mesh_tools.py` reads STL and 3MF as a stream, including Bambu and Orca's `<component>` parts, and draws a thumbnail from an
even sample of the triangles. The largest model an upload allows takes about 120 MB of memory that way instead of 1.5 GB.
`safe_zip.py` opens uploaded archives. It checks each part's size before and during unpacking, so a zip bomb is refused,
and a damaged archive gets a message that says so.

### Starting a print

`print_gate.py` is behind Confirm Print. `printer_control.start_print()` runs it again at the moment of starting and raises
`PrintBlocked` if the answer is "blocked", or "confirm" without a confirmation.

What it finds is advice, and you decide. `start_print(..., confirmed=True, override=True)` gets past every blocking reason
except the ones in `hard`, which are the printer's own refusals: a print already running or paused, or a printer in error.
Confirm Print shows **Print anyway** for the rest. `print_queue.py` sends every queued start through the same gate. Its
automatic starts can't override anything, but your press on Start next can.

`sanity_check.py` separates blocking reasons (a dock error, a colour mismatch) from warnings (overdue maintenance, a close
colour call). `layer_planner.check_nozzles` compares the file's `nozzle_diameter` per tool with what each head reports and
blocks a mismatch. A printer that doesn't report its nozzles gets no verdict on them.

"Fit it to your day" (`day_plan.py`) reads the length and the pauses from the file, your hours, and the time left on the
printer, and tries starts every 15 minutes for the next 36 hours. The queue item then carries `start_at`, and a thread starts
it through the gate when it's due. It waits instead if a print ended on that printer after the planning, because the bed may
still hold a part, or if it's more than 30 minutes late.

`attention.py` takes the pauses in the file, works out the minutes to the next one, and sends one notification ten minutes
before each stop.

### Skipping one object

Snapmaker's U1 process profile turns `exclude_object` on, so Orca writes an `EXCLUDE_OBJECT_DEFINE` for each object, and
the Printer screen can show them on a map of the bed. Klipper's `EXCLUDE_OBJECT NAME=` accepts any name without complaint
(`klippy/extras/exclude_object.py` in Snapmaker's u1-klipper), so the dashboard checks first that something is printing,
that the file defined that name, that it isn't skipped already and that it isn't the last one left. Then it reads the
printer's list back, and a name that isn't on it counts as failed.

### Colours on four heads

`colour_map.py` finds out which filaments a project uses: each object's and part's `extruder`, the filament settings per
feature in `Metadata/model_settings.config` (PrusaSlicer: `Slic3r_PE_model.config`), the height ranges in
`layer_config_ranges.xml`, and the paint on each triangle.

Paint is a string of hex digits read from the end, one 4-bit code each. A leaf holds its state in the top two bits (3 means
"the next digit holds state - 3"), and any other code splits the triangle into children that follow (OrcaSlicer
`TriangleSelector.cpp`, `97e6c71`). Only the states get rewritten. Splits are copied.

The plan gives each filament a head. Unused filaments drop out, four or fewer keep their own head, and more are merged by
average OKLab distance with a large penalty for mixing materials, or each goes to the nearest loaded head. `head_fit` rates
each loaded head against each colour (close up to 0.08, near up to 0.18, far beyond that). If the colour checker has a fresh
calibrated reading for a head, that's the colour it uses, and it says so.

Writing the plan cuts every list per filament in `project_settings.config` down to the heads used, builds the purge matrix
from the largest value of each merged group, and renumbers `extruder`, `support_filament`, `wipe_tower_filament` and the
`*_filament_id` keys. Old keys whose "1" meant "default" keep it.

### More colours than heads

`colour_split.py` keeps every colour of a project with more than four, in one of two ways.

With separate jobs, whole objects are grouped into the fewest sets of at most four colours (an exact search up to 14
objects, a greedy one above). Each job is a copy of the project with the other objects marked `printable="0"`.

With hand swaps, each colour gets the height range it prints in, widened by the solid layers above and below. Colours of one
material whose ranges don't overlap share a head, one after the other. Each swap takes the head that was free first, so
swaps that can wait for each other share a pause. The plan travels in `Metadata/dejavu_hand_swaps.json`. After the engine
has run, `slicer_bridge` puts a `PAUSE` with a comment that names the swap at the right layer, and Confirm Print reads the
comment and tells you what to swap. `plate_project.build` refuses such a copy, because rebuilding the plate would lose the
plan.

### Converting a project

`converter_3mf.py` rewrites `Metadata/project_settings.config` of a project from MakerWorld (Bambu Studio), NexPrint (Elegoo
Slicer), OrcaSlicer, Creality Print, QIDI Studio or Flashforge. It follows Snapmaker Orca's loader (`PresetBundle.cpp`,
`Preset.cpp`): `inherits_group` names Snapmaker's U1 profiles and `different_settings_to_system` lists what the project
keeps, so the bed, the start and end G-code and the tool changes come from Snapmaker's profile. A PrusaSlicer project keeps
its own layout, because Orca opens it with its paint and its extruders (`Plater.cpp`, `En3mfType::From_Prusa`), and only its
colours are fitted.

Bambu Studio and the Orca family lay plates out on a grid: plate *i* sits at column `i % cols`, row `i // cols`, with
`cols = ceil(sqrt(plate count))` and each plate the bed's size × 1.2 from the last (`PartPlate.cpp`). When Orca opens a
project it works out an object's plate from where the object is. A MakerWorld bed is 256 mm and the U1's is 270 mm, so from
plate 2 on, objects used to land between plates or on the wrong one. `reposition_plates` moves all objects on a plate by the
same amount, to the same spot on the U1's plate, and keeps their height, rotation, scale and spacing. If it can't match every
object of a plate, or the plate straddles two grid cells, it leaves the plate alone and the report names it. An object whose
centre would fall off the U1's bed gets a warning.

The command-line engine has sliced all three plates of the converted MakerWorld sample. The checks don't open Snapmaker
Orca's own window. `tests/test_converter_orca_rules.py` holds every converted project to what the loader reads, from its source
at `da53bc5`:

- values are strings or lists of strings (`Config.cpp`, `load_from_json`)
- the filament count is the length of `filament_colour`
- `inherits_group` and `different_settings_to_system` are that count + 2 long: the print profile, each filament, the printer
- every profile named is a real Snapmaker profile that lists the chosen U1 as compatible
- every kept setting belongs to that kind of profile
- the bed size and height match Snapmaker's U1 profile

It does that for 13 kinds of project. Snapmaker's profile facts are in `tests/fixtures/snapmaker_u1_profiles.json`; run
`tools/snapshot_snapmaker_profiles.py` again when Snapmaker updates them. This check found a real bug: a project with more
filament types than colours made Orca read a filament's name as the printer. Missing colours are filled with white now, with
a warning.

A refusal has a code (`CV-101` and so on), the stage it failed at and what to try, and **Copy report** in Files puts it all
on the clipboard for a bug report.

### Finishing a stopped print, and what went wrong

`layer_watch.py` waits for the end of layer one on a real printer and asks `layer_check.py`, which compares the camera's
picture with where the G-code puts each colour ([layer check](layer-check.md)).

`black_box.py` keeps a short rolling record of readings and small camera pictures while a printer runs. A pause, a failure, a
cancel or a problem you report turns it into a recording: 45 seconds before and 20 after. The newest 12 stay, plus the ones
you keep. `/api/blackbox/share` makes one web page of it that loads nothing from outside.

`finish_print.py` touches no printer. `scan()` reads a sliced file's layers and `make()` returns a new file from a chosen
layer on, moved down to the plate, with each head's temperature, pull-back, fan, pressure advance and speed limits as they
stood there. It raises `ValueError` with the reason for a file it can't do this to. `finish_job.py` runs it in the
background and saves the result in the library, where Confirm Print checks it like any other file.

`print_ahead.py` tells Confirm Print on which layer a short spool runs dry, and which colours in the file look alike.

## Slicing

### The engine (`backend/slicer_bridge.py`)

The Slicer runs Snapmaker Orca or OrcaSlicer as a separate program. Install engine downloads Snapmaker's release into its own
folder (`engine_installer.py`), or you point the app at a copy you have. The command line was read from Orca's source (tag
v2.3.2 and main, September 2026: `PrintConfig.cpp`, `OrcaSlicer.cpp`, `Utils.hpp`):

```
--slice 0 --load-settings "machine.json;process.json" --load-filaments "…" --outputdir <temp> model.stl
```

Preset files are checked before Orca starts, because its loader wants `type` and `from`. A run has a time limit and is killed
with its whole process group when it's over. The exit code alone doesn't decide whether it worked: there has to be a G-code
file with printable layers in it. A failure shows the end of Orca's output, and the new file's note says which version made
it. One slice runs at a time, in the background, and a `slicer` event says when it's done.

The program path set from the dashboard must have "orca" in its name, because the dashboard has no login.
`DEJAVU_SLICER_PATH`, set by whoever starts the server, overrides it. What ran on which engine and system is in
[engine support](engine-support.md).

### Profiles, plates and checks

`slicer_profiles.py` finds the installed U1 presets and resolves what they inherit, with limits on size and on circles.
`slicer_working.py` holds the working profile, and the heads, the process and the full settings sheet all write to it. An edit
makes the Preview out of date.

`slicing_contract.py` checks exact layer heights per head. The bridge asks the engine which options it knows, passes the real
heights, and measures from the finished G-code what each head laid down, without the travel and the retractions. Bridges and
the first layer are listed as exceptions.

`layer_planner.py` is the mixed-nozzle calculator behind `POST /api/tools/layer-plan`. Each head's nozzle and preferred layer
height go in. Out come the shared layer grid (the coarsest height that every preferred height is a whole multiple of, within
0.01 mm), each head's real height, and Snapmaker's limits per nozzle (from Snapmaker/OrcaSlicer `8931178`). `farm.js` draws
it and has a copy of the maths for the online demo.

`plate_project.py` reads the source models, keeps the parts of a 3MF, and stores the original files with the editable plate in
a saved project. `project_plates.py` picks one plate of a project and moves it back to its own origin. Both leave the XML
names, the settings per part and the paint as they were.

In the browser, `slicer-model.js` keeps the models, their 12-number transforms, undo and the checks (over the edge, overhangs,
a missing prime tower). `slicer-scene.js` draws them on the U1's plate and finds what you clicked by colour on the graphics
card.

### Photo studio and generated models

`frontend/studio.js` turns a photo into a relief of coloured layers, in the browser, so the photo isn't uploaded. Each filament
is a layer that lets some light through: a layer of thickness *h* passes `exp(-3h / TD)`, where TD (transmission distance) is
the thickness that hides about 95%. For every possible column height it works out the colour you'd see, and each pixel takes
the height whose colour is nearest in OKLab. Where each colour starts is improved by coordinate descent over a sample of the
image. The mesh has one column per pixel, joined into one closed solid, with walls split at every height that meets them so
there are no T-junctions.

It saves a binary STL, or a 3MF with the colour changes in `Metadata/custom_gcode_per_layer.xml`, in the layout OrcaSlicer's
reader expects (`bbs_3mf.cpp`, type 2 is a tool change). `backend/photo_studio.py` supplies the palette, from your spools if
that module is on and with a TD marked as an estimate, and `save()` checks that the model reads and fits the 270 mm volume.

`model_maker.py` makes four-colour image tiles, swatches with measured layers and heightmap reliefs.

## The practice farm and groups of printers

`fleet.broadcast(action, printers, params)` sends preheat, pause, resume, cancel or home to several printers in parallel,
through the same functions as the buttons for one printer, so the same checks apply. Every printer gets its own result:
`done`, `refused` (by the dashboard, for example nothing to pause), `printer_failed`, `not_confirmed` (accepted, but the state
read back is a different one) or `not_connected`. The headline names every printer that failed.

`route_file()` puts a library file on another printer's queue, or moves a waiting item, which leaves the first queue once it's
on the second. `history(days, bucket)` adds up counts, rates, grams and hours per day or week. A rate without any prints is
`None` and not 0%, and a print counts on the day it ended.

`backend/sandbox.py` runs the practice farm on the demo hooks above. A scenario is a list of timed steps: when, which printer
(or `all`, `random`, `random-printing`, `random-idle`, `previous`), and what happens. Five come with it. You can play one or
jump ahead with `step()`, which runs `live_feed.tick()` in short slices split at each step's time, so events, automations, the
queue and notifications happen when they would have. The log says what really happened, so a jam aimed at an idle printer is
logged as refused.

## The 3D twin and the print it shows

`print_preview.py` (`GET /api/print/preview`) reads the running file once: the outer walls and top surfaces per head and
object, the supports and the prime tower. Inner walls and sparse infill stay out because you can't see them. Each point has
its time by the file's own feed rates. There's also a timeline of the nozzle, with the byte offset, time and position after
each move, thinned evenly to about 60,000 points with every layer and tool change kept. The offsets count bytes, so they match
Klipper's `virtual_sdcard.file_position`.

On a real printer the client also subscribes to `motion_report.live_position`, which is where the nozzle is now (`toolhead`
`position` is the last command and runs ahead), and `gcode_move.homing_origin`. Each state carries `sync`: the file position
and size, the live position, the speed factor and whether plastic is coming out.

`Twin3D.sync` in the browser turns a reading into a moment of the file. The byte read gives the latest moment it could be, and
the live position is matched along the path in the 12 seconds before it, with height counting four times. Between readings the
playhead moves at the pace it measured, and each new reading's difference is taken up over 0.3 s. If nothing matches within
2.5 mm, the printer is doing something the file doesn't hold, such as a tool change, and the twin shows the live position. Wall
points carry their time into the shader, so the walls appear as they're laid.

What moves in the model comes from readings too. The extruder's speed moves the filament and turns the spool, and each head's
filament sensor starts a load or an unload (drawn at a typical 25 mm/s, because the printer reports no feeder speed). The
belts run as the CoreXY motors do, and a head slides to its dock only when the carriage is there. Klipper keeps the docks'
exact positions in its config and doesn't report them, so they're spread evenly.

A file up to 32 MB is read inside the request. A bigger one is read in pieces by a background job (`preview_reader.py`, with
the paths in `preview_store.py`), up to 8 GiB, and the answer says how far it is. A read that fails says why and when to try
again. Until the layers are there, the twin shows the objects' outlines see-through and says so.

`tests/test_twin_sync.py` and `tests/test_twin_fx.py` run this code in Node against the sample file.

## The printer's own screen (`onprinter/`)

`onprinter/dvscreen/` is a separate program, also standard library only, for the U1's 480 x 320 touchscreen. It draws into
`/dev/fb0`, reads touches from `/dev/input/event*` and talks to Moonraker on 127.0.0.1:7125. The parts:

| Files | What they do |
|---|---|
| `canvas.py`, `vec.py`, `glass.py`, `icons.py` | The RGB buffer, blending, baked Inter fonts, soft shapes, frosted panels, icons |
| `device.py`, `moon.py` | The framebuffer, touch and backlight, and the printer's state as one plain dictionary |
| `ui*.py`, `looks.py` | The pages and overlays, and the built-in looks |
| `startup.py`, `twin.py` | The start-up with its 3D drawing of the U1 |
| `errors.py`, `filemeta.py`, `firmware.py`, `colourcheck.py`, `sound.py`, `walls.py` | Error codes explained, file details, firmware, the colour checker, tunes, wallpapers |
| `sim.py` | Every page in every look as a PNG, for the tests and the guide |

A new frame is drawn only when `view_key()` changes.

`onprinter/scripts/` puts it on the printer with bind mounts, so Snapmaker's files stay as they are. `gui-launcher.sh` stands in
for `/usr/bin/gui` and starts Snapmaker's screen if `/tmp/dejavu1-use-stock` exists or no keeper runs. `screen-keeper.sh` keeps
one copy running and hands back to Snapmaker's screen on exit code 3, after three crashes in ten minutes, or when the screen
stops. The screen holds `/tmp/dejavu1-screen.lock` and stops an older copy before it draws. `install.sh` has the steps `try`,
`keep`, `off` and `remove`, and writes each file beside the old one before it swaps them.

From the app, `screen_setup.py` does the install over `ssh`: four checks (port 7125, port 22, the screen files, ssh itself), and
then one step in the background. The password goes to ssh through an askpass helper and isn't stored. `screen_looks.py` is the
look maker. It imports `dvscreen` to draw its previews and keeps up to 12 looks. `screen_remote.py` lets you watch the screen
and pick its look: it writes a small request file, and the screen answers with a picture and a note in Moonraker's `logs`
folder. How recent the note is decides whether the picture counts as live. [The guide](on-printer.md) has the rest.

## Colour

`color_check.py` compares the file's colour, the printer's report and the colour checker's reading. Readings arrive through
`companion_sensor.py`, whose API ties a device, a channel and a sensor to one head on one printer. A reading counts for 30
seconds. One that's missing, uncalibrated or poor gives no colour, though the raw values stay visible for troubleshooting.
`sensor_calibration.py` turns raw counts into a colour from a white reference, and a dark one if you recorded it. A replaced
chip, a moved channel or a removed assignment drops the calibration of that head.

In Confirm Print a disagreement is a warning and doesn't block, and a start against it is noted in `colour_overrides.json`. A
printer without a sensor says "no sensor fitted". [The colour checker](colour-checker.md) is the build guide and
[the sensor API](colour-sensor-api.md) is for other hardware. `led_status.py` works out what a dock ring would show; the rings
themselves aren't built.

## AI

`ai_providers.py` reaches a model through a subscription's own program (`claude -p` with its tools off, or
`codex exec -s read-only`, each in an empty temporary folder), a ChatGPT sign-in, an API key for one of 29 services, or a
local address. You can connect several. `ai_vault.py` puts each key in
the system's own store (Windows Data Protection, the macOS Keychain, the Secret Service keyring), reads it back before the save
counts, and falls back to a file only you can read. Keys don't go to the browser, through a redirect or into a backup.

`ai_assistant.py` stands between the model and the printer. The model answers in text, with blocks of JSON that name a tool.
The server checks each step: is the module on, is watch-only off, is there a printer. It asks you first for the steps in
`HIGH_STAKES`, runs the step through `printer_control`, and sends the result back for the next answer. A request can take 12
steps in 6 rounds, the nozzle can't go below 2 mm above the bed, typed G-code is read-only, and `start_print` opens Confirm
Print. The browser asks `/api/assistant/thread` how far it is. In the online demo a script answers in place of a model.
[The assistant's guide](ai-assistant.md) has the rest.

`backend/mcp_server.py` (`start.py --mcp`) lets an AI app on your computer use Deja Vu1, and `backend/terminal.py`
(`start.py --terminal`) does the same for a terminal. Both are separate programs that use the server's public routes, so the
checks that guard a browser guard them too. `ai_bridge.py` decides what an outside AI app may ask.

## Automations

`automations.py` keeps rules as JSON, checks each one before saving, and fires when a condition turns true, with a pause
before it can fire again. The actions run on a worker thread, so a slow network call can't stall the live feed, and the log says
what happened each time. Rules made with demo data on only watch simulated printers and mark what they send "[Demo data]".

## Your own changes and your phone

`your_changes.py` serves a folder in your data folder (`<data>/your-changes/`): `style.css` after every stylesheet, `script.js`
after every script, and pictures and fonts from `files/`. An open page on this computer swaps in a saved stylesheet and offers a
reload for a saved script. A restored backup brings the folder back switched off, and `?mine=0` opens one visit without it.
`window.YourChanges` gives the script a few calls and catches what it throws. [The guide](your-changes.md).

`share_links.py` hands a file or a time-lapse to a phone on the same network with a link that lasts ten minutes. Links live in
memory only: a 32-character random key for the address, a separate short id for the list, 12 open at most. The phone opens
`GET /s/<key>`, and [security](security.md) says what that means.

## The page (`frontend/`)

There's no framework and no build step: about 150 scripts and 40 stylesheets, one per feature, loaded by `index.html` in order.
Fonts come with the app and nothing loads from another site, so the dashboard works offline.

`app.js` and the `app-*.js` files hold the helpers the others use, among them `getJSON`, `runCommand` and the list of
screens. `rail.js` is the sidebar with its places: Overview, Printer, Printer screen, Slicer, Files, Models, AI, Maintenance and
Settings, and under More the Automations, Photo studio and Games. The `workshop-*.js` files hold the live connection, the
printers and the files, and tell the rest what happens through window events (`dv-tab`, `dv-refresh`, `dv-fleet`, `dv-live-event`, `dv-model-open`). `viewer3d.js`
reads STL and 3MF and draws them, `twin3d.js` draws the U1, and `ar.js` shows a model on your desk with WebXR
([AR preview](ar-preview.md)). Games load when you open them.

`i18n.js` puts another language's words where the English text appears ([translating](translating.md)). `text.css` and `text.js`
decide what a text does when it doesn't fit, and `tools/text-audit.js` tries every screen with very long names.

### Buttons and what they show

Every control goes through `runCommand` (`app-shell.js`). It shows "Pausing…", sends the command, and then shows what the
printer reports back, or the reason it failed. Pressing Pause doesn't make the page say "Paused". The printer does.

A panel whose module is off says so and has a Turn on button. Its controls carry `data-module-body="<id>"` and hide, and a
`data-module-off="<id>"` slot takes their place.

Moving things ease toward each new reading. Each frame closes 0.18 of the gap, corrected for the frame rate, so a 60 Hz and a
120 Hz screen look the same.

### On a phone

Below 720 px a bar at the bottom holds Overview, Printer, Slicer and Files, and More opens the other places. Above it sit
Pause or Resume, a Cancel you hold down, and Start next. The hold uses `touch-action: none` and ends on `pointerup` or
`pointercancel` anywhere on the page, so a finger that slides off can't leave it running. The notification orb and Ask are in the
corner (`strip.js`), and Halt is on the Printer screen.

### Glass

The look is Apple's Liquid Glass: a backdrop blur, refraction at the edge through an SVG filter, a highlight that follows the
pointer, a thin bright rim and a shadow. Only Chromium applies an SVG filter inside `backdrop-filter`. Safari and Firefox drop
that line and keep the blur, which still looks right.

Only what floats gets the full material: the sidebar, the dock, menus, sheets and dialogs. Cards keep the tint, the highlight
and the rim without the blur, because behind them there's only the background, and an invisible blur would still be computed
every frame. Rows and tiles share one glass surface with thin lines between them, for the same reason. The background glows are
still gradients and not an animated blur, because every pane has to look through them.

`prefers-reduced-transparency` and `prefers-reduced-motion` switch off the blur and the movement, and `prefers-contrast` brings
solid panels with real borders.

`--accent`, `--ok`, `--warn` and `--bad` are for fills, dots and borders. As small text they'd be too pale (WCAG asks for
4.5:1), so text uses `--accent-text`, `--ok-text`, `--warn-text` and `--bad-text`, each measured at 4.7:1 or better on white, on
the page and on the badge tint of its own colour. The accent is blue until you pick another in Settings, Look.

### Without a server

The pages also work as plain files, which is how the public site publishes them. `app.js` asks `/api/health` first. With no
answer, `getJSON` and `postJSON` stop sending requests, a banner says the server isn't there, and every card that needs it says
so in one line. The Studio, viewing a local G-code, STL or 3MF, AR, the games and the preferences still work.

If `frontend/demo/recording.json` is there, the page plays that instead: the online demo. `tools/online-demo/record.py` makes
the recording from the real server in a temporary data folder. It asks every GET route for each of the three simulated
printers, takes 150 frames of the live feed one second apart, with a jam at 75 s, and copies the sample files. In the page,
`startTour()` replaces `window.fetch` for `/api/` addresses, answers from the recording and loops the live part with fresh ids
and times.

A few things run for real in the demo. It has its own small slicer (`demo-slicer-worker.js`, marked "Not for printing" in every
file), the printer screen's own pages to press (`demo-screen.js`) and a copy of the mixed-nozzle planner, which
`tests/test_layer_planner.py` compares with the Python on 409 inputs. Any other POST answers 409 with "Not in the online
demo...". `tests/test_online_demo.py` fails if a GET route is missing from the recording or if anything in it isn't simulated.

## Tester mode

`tester.py` keeps a record of how the app behaved while someone used it, so a tester can send one file and doesn't have to write
everything down. It's off until you switch it on in Settings, and it doesn't record in the online demo. `DEJAVU_TESTER=0`
keeps one run out of it.

The page (`tester.js`) notes screens, presses, switches, shortcuts, requests, errors with the press before them, freezes over
200 ms, and how smoothly the 3D parts draw. The server adds prints, connections, refused commands, slices, updates, slow answers
and its own memory use. It all goes into JSON Lines files in `<data>/tester/`, and nothing is sent anywhere. You save a zip and
attach it to a message yourself.

`tester.mask()` takes out addresses, keys, Wi-Fi names, serial numbers, folders with a user name in them, and the names of
files, printers and spools, before anything reaches the disk. The report builder does it again. A file shows up as "file 3,
.3mf, 2.4 MB".

`tester_report.py` builds the zip: `report.html`, `report.json`, `findings.md`, `events.jsonl` and a README. The report starts
with at most ten faults in Deja Vu1 to fix first, each with what happened, how often, and where to look in the code
(`tester_causes.py`). If the raw events would pass 20 MB, the oldest routine ones become one line per day. The 22 questions are
in `tester_questions.py`, and `tools/tester-reports.py` puts several reports together.

## Storage, backups and updates

Everything is plain JSON under `backend/data/`, plus the file library, thumbnails and time-lapse frames. There's no database.
Each file is made when it's first needed. Git ignores the folder, so a fresh clone starts with the same demo state.

`backup.py` copies the data with sizes and checksums and blanks the connection secrets. A restore checks the whole archive first
and writes into a new folder, so your current data stays where it is. Automations and the queue start switched off in the
restored copy, until you've had a look.

`app_updates.py` checks one fixed GitHub release address, verifies the download's digest and takes only the files on its list.
`start.py` supervises the server. After the server has stopped it puts the new files in place, starts it, checks its version, and
puts the old files back if that fails. Your data folder isn't part of any of this. [Releases and updates](releasing.md) has
the details.

`frontend/launchpad.js` is the setup and the update card. `frontend/sw.js` only caches the page that says you're offline.

## Testing

```
python3 -m unittest discover tests
```

The tests use Python's `unittest`, with about one file per module. [What has been tested](testing.md) has the count and says
what ran on a real U1 and what ran on a stand-in. Printers, WLED, Home Assistant and the slicing engine have stand-ins built
from their source, `test_concurrency.py` runs slow printers on real threads, and the browser tests open the real dashboard in
headless Chromium at desktop and phone sizes. They're skipped where Chromium or Playwright isn't installed.
