# The web API

Everything the dashboard shows comes from a small JSON API on the same address (`http://localhost:8000` by default), so a script can use it too. This page says what most addresses do and what to send them. The [generated list](ai/generated/routes.md) has every address, and the code is in `backend/app_get.py` and `backend/app_post.py`.

- Add `?printer=<id>` to ask about one printer. Without it you get the default printer.
- With no printer connected, anything that reads printer data answers `{"connected": false, "demo": false}` and no numbers. `?demo=1` asks for simulated data, and those answers carry `"demo": true`.
- A module that is switched off answers 403, and so does a POST from another website.
- [Security](security.md) says which devices may use it.

## Status

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/connection` |  | Is a printer connected? |
| GET | `/api/modules` |  | Every module and its on/off state |
| POST | `/api/modules/<id>/toggle` | `{"enabled": bool}` | Switch a module on or off |
| WS | `/api/live` |  | Live state + events (WebSocket) |
| GET | `/api/live/snapshot` |  | The live state, for polling |
| GET | `/api/live/events?since=` |  | Events after an id, for polling |
| GET | `/api/leds` |  | Simulated LED ring states |
| GET | `/api/printer` |  | The simulated printer's raw state |
| GET | `/api/printer/job` |  | The running job: file, time, grams, what each toolhead prints |
| GET | `/api/chamber` |  | Chamber temperature now + last 30 minutes |
| GET | `/api/health` |  | The print health gauge |
| GET | `/api/sanity` |  | Is it safe to print right now? |

## Several printers

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/fleet` |  | One overview row per printer |
| GET | `/api/fleet/registry` |  | Printers you added by address, each with its link |
| POST | `/api/fleet/registry` | `{"moonraker_url", "name" (optional), "api_key" (optional)}` | Add one. Without a name it gets the printer's own |
| POST | `/api/fleet/registry/<id>/update` | `{"name", "moonraker_url", "api_key"}`, only what changes | Rename it, move it to another address or sign in. A saved key isn't sent to a new address |
| POST | `/api/fleet/registry/<id>/remove` |  | Remove one |
| POST | `/api/fleet/broadcast` | `{"action": "preheat\|pause\|resume\|cancel\|home", "printers": [ids] (empty = all), "params": {...}}` | One row per printer: ok, or why not |
| POST | `/api/fleet/route` | `{"filename", "to"}` or `{"from_printer", "item_id", "to"}` | Send a file or a queued print to another printer's queue |
| GET | `/api/fleet/queues` |  | Every printer's queue |
| GET | `/api/fleet/history?days=30&bucket=day\|week` |  | Prints, completed vs failed, grams, hours over time |

## Adding a printer

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/printers/diagnostics?printer=<id>` |  | A real printer's connection: state, last error, and the last exchanges with its Moonraker (what was sent and received) |
| POST | `/api/printers/discover` | `{"wider": true}` | Find Moonraker on the home network (mDNS, then port 7125); also nearby home ranges and the Tailscale network |
| GET | `/api/printers/network` | | Whether macOS keeps Deja Vu1 off the home network; asking brings up its question |
| POST | `/api/printers/network` | `{}` | Open the Mac's setting for that (only from the computer itself) |
| POST | `/api/printers/test` | `{"moonraker_url", "api_key"}` | Try a Moonraker address before adding it |
| POST | `/api/printers/login` | `{"moonraker_url", "username", "password"}` | Read a printer's API key with its web-page login |
| POST | `/api/camera/find` |  | Find and save the selected printer's camera feed |

## Controlling the print

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/printer/control/capabilities` |  | What the printer offers and its limits |
| GET | `/api/printer/control/console` |  | The latest console lines |
| POST | `/api/printer/control/start` | `{"filename": "...", "confirmed": true}` | Start a print |
| POST | `/api/printer/control/pause` |  | Pause |
| POST | `/api/printer/control/resume` |  | Resume |
| POST | `/api/printer/control/cancel` |  | Cancel |
| POST | `/api/printer/control/exclude` | `{"name"}` | Skip one labelled object, the rest keep printing |
| POST | `/api/printer/control/temperature` | `{"toolhead": "T0", "target": 220}` | Set a heater |
| POST | `/api/printer/control/home` | `{"axes": ["X","Y","Z"]}` | Home the axes |
| POST | `/api/printer/control/gcode` | `{"command": "G28"}` | Send one line of G-code |
| GET | `/api/print/confirm?file=...` |  | The Confirm Print summary (gate) |
| GET | `/api/print/preview` |  | The running print's visible walls per toolhead (3D twin); `?file=` names a sample on a simulated printer |
| GET | `/api/print/colours?file=...` |  | The colours a file prints, by layer, and the pauses it asks for |
| GET | `/api/print/next-stop` |  | When the running print next stops for you (a filament change or pause) and why |

## Care

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/maintenance` |  | What's due |
| GET | `/api/maintenance/history` |  | Completed maintenance log |
| POST | `/api/maintenance/done` | `{"task_id": "..."}` | Mark a task done |
| POST | `/api/maintenance/swap` | `{"kind", "toolhead", "nozzle"?}` | Record a nozzle/hotend swap |
| POST | `/api/maintenance/snooze` | `{"task_id", "days": 1\|3\|7}` | Hide a due task from alerts for a while |
| GET | `/api/insights` |  | Findings from the printer's own print history |
| GET | `/api/logbook?q=` |  | This printer's logbook: problems, fixes, print hours (search with q) |
| POST | `/api/logbook/add` | `{"problem", "fix", "tags"}` |  |
| POST | `/api/logbook/<id>/fix` |  | Or delete |

## Files, projects and colours

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/import/orca` |  | Presets and recent projects found in Orca on this computer |
| POST | `/api/import/orca/projects` | `{"ids"}` | Copy recent projects into Files |
| POST | `/api/import/orca/profile` | `{"name", "machine", "process", "filaments"}` | A profile from your presets |
| GET | `/api/projects` |  | Every project Files can open: the library and every slicer's recent projects, newest first |
| GET | `/api/projects/thumb` |  | `?key=file:<name>\|slicer:<id>` the picture a project carries for its first plate |
| POST | `/api/projects/open` | `{"key", "plan"?, "again"?}` | Bring a project in and set it up for the U1 |
| POST | `/api/projects/reveal` | `{"key", "how": "open"\|"show"}` | Open it with this computer's .3mf program, or show its folder |
| POST | `/api/projects/settings` | `{"slicers": true\|false}` | May Files list the projects in your slicers (asked once; this computer only) |
| GET | `/api/files` |  | The file library |
| GET | `/api/files/thumb?name=` |  | A file's thumbnail (PNG) |
| GET | `/api/files/raw?name=` |  | The file itself (3D viewer, download) |
| GET | `/api/files/lines?name=&offset=&limit=&q=` |  | |
| GET | `/api/files/analysis?name=` |  | G-code analysis + toolpath |
| POST | `/api/files/upload?name=` |  | Raw file bytes as the request body (&keep=1: doesn't replace a file, picks name-2.stl instead) |
| POST | `/api/files/samples` |  | Add the sample files |
| POST | `/api/files/delete` | `{"name"}` | Delete a file |
| POST | `/api/files/edit` | `{"name", "edits": [...]}` |  |
| POST | `/api/files/restore` | `{"name"}` |  |
| POST | `/api/files/opened` | `{"name"}` |  |
| POST | `/api/files/folder/create` | `{"name"}` | A new, empty folder (answers like GET /api/files) |
| POST | `/api/files/folder/rename` | `{"name", "to"}` | A name that is taken (any capitals) is refused |
| POST | `/api/files/folder/delete` | `{"name"}` | Its files stay in the library, in no folder |
| POST | `/api/files/folder/move` | `{"names": [...], "folder"}` | "" takes the files out of their folder; a new name makes the folder |
| POST | `/api/convert` | `{"name", "plan"?}` | MakerWorld/NexPrint/Orca forks/PrusaSlicer -> U1 |
| GET | `/api/colours/plan?name=` |  | A project's filaments and the suggested head for each |
| POST | `/api/colours/apply` | `{"name", "plan"}` | A copy using at most the U1's four heads |
| GET | `/api/colours/split?name=` |  | More colours than heads: the fewest jobs of four, or one print with hand swaps |
| POST | `/api/colours/split/jobs` | `{"name"}` | One copy per job, the other objects switched off |
| POST | `/api/colours/split/swaps` | `{"name"}` | One copy with the hand-swap pauses planned (added to the G-code when sliced) |
| GET | `/api/profiles/diff?a=&b=` |  | Side-by-side slicer settings |
| GET | `/api/studio/palette` |  | Colours to build with (your spools) |
| POST | `/api/studio/save?name=&note=` |  | The STL/3MF the studio built, as the request body |
| GET | `/api/handoff?device=` |  | "continue where another device was" |
| POST | `/api/handoff` | `{"device_id", "device_name", "view"}` |  |

## Slicer

| | Address | Sends | What it does |
|---|---|---|---|
| POST | `/api/tools/layer-plan` | `{"heads": [{toolhead, nozzle, height}], "exact", "part_height"}` | Mixed-nozzle layer plan |
| GET, POST | `/api/slicer/settings` | `{"slicer_path", "timeout_s", "default_profile"}` |  |
| GET | `/api/slicer/schema` |  | The process settings the profile editor shows (Orca names, limits) |
| POST | `/api/slicer/check` |  | Runs "<slicer> --help": is it there, which version? |
| POST | `/api/slicer/profiles` | `{"name", "machine", "process", "filaments": [...]}` |  |
| POST | `/api/slicer/profiles/<id>/remove` |  | |
| POST | `/api/slicer/profiles/stock` |  | A profile from Snapmaker's stock U1 presets that fit the fitted heads |
| POST | `/api/slicer/slice` | `{"name", "profile", "queue": bool}` | Starts a job |
| POST | `/api/slicer/step?name=` |  | Raw .step or .stp bytes; the engine turns them into an STL in the library |
| GET | `/api/slicer/jobs` |  | Every recent job: running, done, queued or failed () |

## Queue and automations

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/queue` |  | This printer's print queue |
| POST | `/api/queue/add` |  | Or remove or move or auto or start-next or clear-done |
| GET | `/api/day-plan?file=&tz=` |  | When a print's stops and end fall if started now, and the earliest start that puts them all in your hours (tz: the browser's minutes east of UTC) |
| POST | `/api/day-plan/hours` | `{"from", "to"}` | The hours you are usually around (whole hours, may wrap midnight) |
| POST | `/api/queue/bed-clear` | `{"job_key"}` | "Part removed, bed clear" for the print that ended last |
| GET | `/api/automations` |  | Rules |
| GET | `/api/automations/log` |  | What fired, and what happened |
| POST | `/api/automations` | `{"rule": {...}}` | Add a rule |
| POST | `/api/automations/<id>/update` |  | Or delete or test |

## Past prints

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/prints?q=&status=` |  | The print record: running, queued and ended prints, newest first |
| GET | `/api/prints/item?id=` |  | One print in the record |
| GET | `/api/prints/picture?id=` |  | The camera picture from the end of a print |
| GET | `/api/prints/recall?file=` |  | What the record knows about a file in Files: how often it printed, the last time, the last time it worked and the last time it did not |
| GET | `/api/prints/repeat?file=` |  | The print to repeat ("print it like the time it worked") and what differs now |
| GET | `/api/prints/facts` |  | Facts from the ended prints, each with the prints behind it |
| GET | `/api/prints/replay` |  | One ended print to replay: its trace, its events, its time-lapse; `?id=` |
| GET | `/api/prints/replay/layers` |  | That print's G-code layers for the twin, from Files or a demo sample; `?id=` |
| POST | `/api/prints/note\|forget` | `{"id", "note"}` | A note on a print; `{"id"}` remove it from the record |
| POST | `/api/prints/settings` | `{"keep_days": 30\|90\|365\|0}` | How long the record is kept |
| GET | `/api/timelapse` |  | Recorded prints for this printer |
| GET | `/api/timelapse/frames?session=` |  | |
| GET | `/api/timelapse/printer` |  | The printer's own recorded videos, and the copies kept here |
| GET | `/api/timelapse/printer-video?root=&path=` |  | One of the printer's videos, straight from it |
| GET | `/api/timelapse/video?name=` |  | A copy kept here |
| POST | `/api/timelapse/keep\|forget` |  | Keep a copy of a printer video here `{root, path}`; forget one `{name}` |
| GET | `/api/timelapse/frame?session=&name=` |  | |
| GET | `/api/compare` |  | "what changed?" + likely cause |
| GET | `/api/compare/repeat` |  | Settings from the last clean print |
| GET | `/api/compare/side-by-side` |  | Current job vs last clean run |

## Filament and cost

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/filament` |  | Spool inventory + idle-spool flags |
| GET | `/api/filament/check` |  | Does inventory cover the current job? |
| POST | `/api/filament/spoolman` | `{"url"}` | Import spools from Spoolman (updates ones imported before) |
| GET | `/api/filament/forecast` |  | Grams left and prints left per spool |
| POST | `/api/filament/spools` |  | Add a spool (grams_remaining null = unknown; weight_source weighed\|estimated) |
| POST | `/api/filament/spools/<id>/remove` |  | |
| GET | `/api/filament/charges` |  | The last finished prints charged to a roll (the roll fixed at print start) |
| POST | `/api/filament/charges/<id>/move` | `{"spool_id"}` | The explicit correction: charge another roll instead |
| POST | `/api/filament/spools/<id>/grams` | `{"grams_remaining": 500, "weight_source": "weighed"}` | Null = unknown |
| GET | `/api/cost/history` |  | Cost of recent print jobs |
| GET | `/api/cost/current` |  | Estimated cost of the job in progress (`{"printing": false}` when idle) |
| GET | `/api/cost/settings` |  | |
| POST | `/api/cost/settings` | `{"electricity_rate_per_kwh": 0.15, ...}` |  |

## Camera and first-layer check

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/camera` |  | Camera feed + freeze watchdog |
| GET, POST | `/api/camera/settings` |  | The MJPEG stream address |
| GET | `/api/camera/stream` |  | The camera, relayed (MJPEG) |
| GET | `/api/camera/live` |  | The printer's built-in camera as a live MJPEG stream |
| GET, POST | `/api/camera/webrtc/settings` |  | Optional go2rtc address (low latency) |
| POST | `/api/camera/webrtc/offer` |  | Pass a WebRTC offer to go2rtc, return its answer |
| GET | `/api/layercheck` |  | The first-layer check: setup, settings and the latest results |
| GET | `/api/layercheck/picture` |  | `?kind=last\|setup` the camera picture that was judged or set up |
| POST | `/api/layercheck/...` |  | Run, setup-model, setup-picture, corners, forget, settings |

## Colour checker

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/colorcheck` |  | Demo comparison or physical sensor observations |
| GET | `/api/colorcheck/sensors` |  | Assigned companion sensors and reading status |
| POST | `/api/colorcheck/sensors` |  | Version 1 physical sensor assignments, per printer |
| POST | `/api/colorcheck/readings` |  | One version 1 companion observation |
| POST | `/api/colorcheck/calibration` | `{"toolhead", "step": "white"\|"dark"\|"clear"}` | Record or forget a reference |
| POST | `/api/colorcheck/command` | `{"toolhead", "cmd": "set"\|"autogain"\|"new_sensor", ...}` | Queued for the sensor's next reply |
| GET | `/api/colorcheck/prefs` |  | The colour checker's options: sensitivity, steadiness, on the printer's screen, names |
| POST | `/api/colorcheck/prefs` | `{"sensitivity", "smoothing", "on_screen", "names"}` | Change any of them |
| GET | `/api/colorcheck/connection` |  | This computer's network addresses and the printer id, for setting up a Wi-Fi sensor |
| GET | `/api/colorcheck/bench` |  | Bench readings of known spools (`?full=1` adds the raw counts, for the report) |
| POST | `/api/colorcheck/bench` | `{"toolhead", "spool": {brand, material, name, hex}, "blind", "insertion", "mode"}` | Keep the latest reading |
| POST | `/api/colorcheck/bench/delete` | `{"id"}` or `{"spool": key}` | Remove bench readings |
| GET | `/api/colorcheck/overrides` |  | Prints started against the colour sensor's reading, newest first |
| GET | `/api/benchtest` |  | The bench test page: spools, references, the latest reading, what was measured |
| GET | `/api/benchtest/results` |  | The bench test's scores, patterns and every spool compared |
| GET | `/api/benchtest/report.html` |  | The same as one page (also readings.csv, everything.json, summary.md) |
| POST | `/api/benchtest/measure` | `{"kind": "spool"\|"white"\|"dark", "spool", "count"}` | Collect the next readings |
| POST | `/api/benchtest/reading` |  | One reading from a colour checker on USB |
| POST | `/api/benchtest/note\|spool\|delete\|restore\|stop\|command` |  | Notes, spools, undo, stop, the sensor's brightness |

## The printer's own screen

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/on-printer` |  | When Deja Vu1 runs on the U1 itself: which screen the touchscreen shows |
| GET | `/api/on-printer/install` |  | The Install button's facts: a printer address added here, whether ssh is there |
| POST | `/api/on-printer/install` | `{"address", "mode": "try"\|"keep"\|"remove", "phone"}` | This computer only: open a window that puts the screen on the printer (ssh asks the root password there) |
| GET | `/api/printer-screen?address=` |  | This computer only: the Printer screen place's live checks (printer answers, Root Access on, screen files here, ssh here, the last run). Changes nothing |
| GET | `/api/printer-screen/job` |  | This computer only: the running or last setup step, its stage and percentage |
| POST | `/api/printer-screen/run` | `{"address", "mode", "password", "phone"}` | This computer only: one step on the printer (check, try, keep, off, remove); the password stays in memory |
| POST | `/api/printer-screen/forget-key` | `{"address"}` | This computer only: trust the printer's new key after an update |
| POST | `/api/on-printer/screen` | `{"screen": "deja_vu1"\|"snapmaker"}` | Switch the touchscreen until the next restart |
| POST | `/api/on-printer/stay` | `{"stay": true\|false}` | Start Deja Vu1 after restarts of the printer, or stop doing that |
| GET | `/api/screen-looks` |  | The printer screen's looks: built in, saved here, the colour names and scenes |
| GET | `/api/screen-looks/printer` |  | The look files the selected printer holds for Deja Vu1's screen |
| POST | `/api/screen-looks/preview` | `{"look", "scene"}` | The printer's screen drawn with a look, as a PNG data address, and contrast advice |
| POST | `/api/screen-looks/read` | `{"text"}` | What an AI wrote: the look, notes and a reply to send back to it |
| POST | `/api/screen-looks/save` | `{"look", "id"?}` | Keep a look (on the printer: straight into the screen's looks folder) |
| POST | `/api/screen-looks/delete` | `{"id"}` | Delete a kept look |
| POST | `/api/screen-looks/send` | `{"id"}` | Put a kept look in the selected printer's looks folder (Moonraker upload) |
| POST | `/api/screen-looks/printer-delete` | `{"name"}` | Delete a look file from the printer |
| GET | `/api/screen-remote` |  | What Deja Vu1's screen on the printer shows now: look, page, its looks, live or not |
| GET | `/api/screen-remote/picture` |  | The picture that screen last copied while watched (PNG) |
| GET | `/api/screen-remote/network-log` |  | The printer's connection log , newest first (Wi-Fi, SSH, memory) |
| POST | `/api/screen-remote/ask` | `{"look"?, "seconds"?}` | Switch the screen's look and/or have it send its picture |
| POST | `/api/screen-video/try` | `{"link"}` | Make a few seconds of a YouTube video into pictures here and return one |
| POST | `/api/screen-video/play` | `{"link"}` | Play a YouTube video on the selected printer's own screen |
| POST | `/api/screen-remote/back` |  | Bring Deja Vu1's screen back after a visit to Snapmaker's screen |

## AI assistant

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/assistant` |  | The AI assistant: providers, which is connected, mode, limits (never a key) |
| GET | `/api/assistant/thread` |  | One conversation: messages, busy, the step waiting for a yes |
| GET | `/api/assistant/chats` |  | Saved conversations, newest first (kept on this computer) |
| GET | `/api/parts` |  | The parts the assistant made: versions, size, weight if solid, closed or not |
| POST | `/api/parts/start\|use\|recheck\|rename\|forget` |  | Start a part from a library model, go back to a version, measure again, rename, forget the record |
| POST | `/api/assistant/key\|forget` |  | Save or forget a provider's key (kept by the system keyring where there is one) |
| POST | `/api/assistant/models\|test\|select` |  | List a provider's models, check the connection, choose the AI in use, a model, the mode and the steps that never ask |
| POST | `/api/assistant/check` |  | Whether a plan's program is installed and signed in |
| POST | `/api/assistant/signin` |  | Sign in to a plan from the app: ChatGPT (Sign in with ChatGPT) or Claude Code |
| POST | `/api/assistant/estimate\|budget` |  | Tokens and cost before sending; your prices and spending limit |
| POST | `/api/assistant/watch` |  | Print watch: a camera check by the AI every few minutes while a real printer prints |
| POST | `/api/assistant/watch/now` |  | Print watch: look through a real printer's camera now |
| POST | `/api/assistant/watch/judge` |  | Print watch: mark a look right or wrong, or ignore things like it |
| POST | `/api/assistant/watch/rehearse` |  | Print watch: judge one frame of a recorded time-lapse, as if live |
| GET | `/api/assistant/watch/picture` |  | The last picture print watch studied for `?printer=`, or one look's with `?look=` |
| POST | `/api/assistant/chat\|decide\|stop\|clear` |  | Say something, approve or decline a step, stop, start over |

## Who may use it

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/app/watch-only` |  | Is watch-only mode on (no command reaches a real printer)? |
| POST | `/api/app/watch-only` | `{"on": true\|false}` |  |
| GET | `/api/remote` |  | Tailscale on this computer: connected? shared address? |
| POST | `/api/remote/share\|stop` |  | Share the dashboard privately with Tailscale Serve, or stop (this computer only) |
| POST | `/api/remote/link` |  | A pairing QR code for the shared address |
| GET | `/api/pairing/devices` |  | Paired devices |
| POST | `/api/pairing/code` |  | Make a pairing code |
| POST | `/api/pairing/link` | `{"base": page origin}` | Address for a phone + a one-time code + its QR code |
| POST | `/api/pairing/redeem` | `{"code": "...", "device_name": "..."}` | Pair this device with a code |
| POST | `/api/pairing/devices/<id>/unpair` |  | Unpair one |
| GET | `/api/pairing/status` |  | Device lock on?, this computer?, this device paired? |
| POST | `/api/pairing/lock` | `{"on": bool}` | The old switch: on = paired devices only, off = any device |
| POST | `/api/pairing/mode` | `{"mode": "anyone"\|"paired"\|"this_computer"}` | Who may use the dashboard |
| POST | `/api/pairing/devices/revoke-all` |  | Unpair every device (this computer only) |
| GET | `/api/security` |  | Who can reach the dashboard now, devices, recent commands from other devices |
| POST | `/api/security/log/clear` |  | Empty the record of commands from other devices (this computer only) |
| POST | `/api/share` | `{"kind": "library"\|"timelapse", "name"}` | A ten-minute link and QR code to one file (this computer only) |
| GET | `/api/share` |  | The open links (no keys) (this computer only) |
| POST | `/api/share/stop` | `{"id"}` or `{"all": true}` | End a link (this computer only) |
| GET | `/s/<key>` |  | The shared file as a download; the key is the only credential (share_links.py) |

## The app itself

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/app/memory` |  | Safety copies of the dashboard's records; repairs made |
| POST | `/api/app/memory/snapshot` |  | Make a safety copy now |
| POST | `/api/app/selfcheck` |  | The "Check it yourself" checks |
| POST | `/api/app/memory/restore` | `{"id", "file"?}` | Write a safety copy back, then restart |
| GET | `/api/tester/status` |  | Tester mode: days used, actions, errors and slow spots recorded so far (module "tester") |
| GET | `/api/tester/report.html` |  | The tester report as one readable page (`?theme=light\|dark`) |
| GET | `/api/tester/report.zip` |  | The report as deja-vu1-tester-report-YYYY-MM-DD.zip to attach to a forum message |
| POST | `/api/tester/events` | `{"events": [...]}` | The browser's batch of events ; private details are hidden |
| POST | `/api/tester/delete` |  | Delete everything Tester mode recorded (the answers too) |
| GET | `/api/tester/study` |  | How many of the 22 questions are answered (`?questions=1` adds the questions, the saved answers and hints) |
| POST | `/api/tester/answers` | `{"answers": {"q19": {"c": null, "t": "..."}, "q16": {"c": "didnt_try"}}}` | Each answer is masked and kept on this computer |
| POST | `/api/app/updates/git` |  | Update a git checkout (fast-forward only) |
| POST | `/api/app/repair` |  | Put the newest published files back over this copy, then restart |
| POST | `/api/app/restart` |  | Restart the dashboard (launcher only) |
| POST | `/api/app/stop` |  | Stop the dashboard (from this computer only) |
| GET | `/api/updates` |  | Moonraker/Klipper update status |
| GET | `/api/backup` |  | Download a zip of this app's data |
| GET | `/api/notifications/settings` |  | |
| POST | `/api/notifications/settings` |  | |
| GET | `/api/notifications/queue` |  | |
| POST | `/api/notifications/test` | `{"message": "..."}` |  |

## WLED and Home Assistant

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/wled/settings` |  | |
| POST | `/api/wled/settings` | `{"host": "192.168.1.42", ...}` |  |
| POST | `/api/wled/test` |  | Checks the configured WLED device |
| POST | `/api/wled/push` |  | Pushes current ring states to it |
| GET | `/api/homeassistant/settings` |  | |
| POST | `/api/homeassistant/settings` | `{"base_url": "...", "token": "..."}` |  |
| POST | `/api/homeassistant/push` |  | Pushes printer state as HA sensors |

## Demo only

| | Address | Sends | What it does |
|---|---|---|---|
| GET | `/api/demo/status` |  | |
| POST | `/api/demo/fail-next` | `{"action": "pause"}` | Make the next one fail |
| POST | `/api/demo/time-scale` | `{"scale": 60}` | Fast-forward the simulation |
| POST | `/api/demo/reset` |  | Restart every simulated printer |
| GET | `/api/sandbox` |  | Farm, scenario, clock and what each step did |
| POST | `/api/sandbox/farm` | `{"count": 8, "busy_fraction": 0.5}` |  |
| POST | `/api/sandbox/teardown` |  | Remove the printers the sandbox added |
| POST | `/api/sandbox/scenario` | `{"preset": "jam"}` or `{"steps": [{"at_s", "printer", "event", "params"}]}` |  |
| POST | `/api/sandbox/run` | `{"running": bool}` |  |
| POST | `/api/sandbox/speed` | `{"speed": 60}` |  |
| POST | `/api/sandbox/step` | `{"seconds": 600}` | Move the farm forward now |
| POST | `/api/sandbox/fire` | `{"event", "printer", "params"}` | One event, now |
| POST | `/api/sandbox/reset` |  | |
