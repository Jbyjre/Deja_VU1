# Architecture

Read this when: you are going to explain how Deja Vu1 works, find where a behaviour lives, or change the code. `generated/code-map.md` has one line for every module, script and tool, and `generated/routes.md` lists every web route. They are produced from the code, so they never go stale. This file is the mental model they do not give. `docs/architecture.md` is the long human version (about 1,100 lines: search it, do not read it whole).

## The shape

```
 Snapmaker U1 (or a stand-in, or simulated printers)
        |  Moonraker: HTTP + WebSocket, port 7125
        v
 backend/moonraker_client.py   real printers
 backend/mock_moonraker.py     the one interface every module calls; simulated printers live here too
        |
        v
 feature modules (printer_control, print_gate, maintenance, notifications, automations, ...)
        |
 backend/modules.py            on/off registry; the server answers 403 for a switched-off module
 backend/live_feed.py          one thread, 250 ms tick, a numbered snapshot and numbered events
        v
 backend/app.py                standard-library HTTP server + JSON API + WebSocket at /api/live
        v
 frontend/                     plain HTML, CSS and JavaScript, served as files, no build step
```

- Server: `http.server.ThreadingHTTPServer` from the standard library. `backend/app.py` holds the route tables, the security checks and `DejaVuHandler`. The GET answers are in `app_get.py`, the POST answers in `app_post.py` and shared helpers and the route tables in `app_shared.py`. `backend/websocket.py` is a hand-written RFC 6455 implementation.
- No dependencies: Python 3.8 or newer, standard library only. Nothing is installed with pip. The frontend has no framework and no build.
- **The browser** opens `/api/live`. If the WebSocket cannot open it falls back to asking `/api/live/snapshot` and `/api/live/events` once a second, and its status badge says "Polling 1 s".

## The one rule

Only `mock_moonraker.py`, and behind it `moonraker_client.py`, know where printer data comes from. Every other module asks for history, live state or update status and gets plain Python dictionaries. None of them holds a URL, an HTTP call or any knowledge of Moonraker's wire format. This is why the whole project runs on a laptop with no printer, and why a real printer changed none of the decision logic.

Modules that keep the dashboard's own settings (`modules.py`, `pairing.py`, `access_log.py`, `filament_inventory.py`, `notifications.py` and similar) never go through `mock_moonraker.py`. They read and write their own JSON files.

## Live data

- A real printer has its own connection thread that keeps Moonraker's WebSocket open and merges each `notify_status_update` into an in-memory copy. Klipper sends updates every 0.25 s, so the 250 ms tick in `live_feed.py` reads from memory only. A slow or lost printer cannot stall the feed, and one printer failing is logged and skipped while the others update.
- The tick also notices changes (started, paused, resumed, finished, failed, cancelled). They become numbered events that drive automations, time-lapse frames, queue advancement and the finished-print summary.
- A control action (pause, start, move) does not wait for the tick. The server sends the command, reads the printer straight back, returns that state to the caller and pushes it to every open dashboard. The browser shows only what came back. A refused command is shown as refused, in the printer's words.

## Printing safely

- `backend/print_gate.py` is Confirm Print. It reads the G-code (`gcode_tools.py`) and the printer together and returns a verdict (clear, warn or block) with reasons. `frontend/workshop-camera.js` draws the dialog. The server runs the same check again at the moment a print starts, so a dialog drawn earlier cannot let a changed state through. `override=True` is a person's **Print anyway**: the firmware decides what is impossible. The print queue's automatic starts never override.
- `backend/printer_control.py` and `backend/control_safety.py` hold controls that could harm a running print. Halt, pause, cancel and Restart firmware always go through. Watch-only mode makes the server refuse every write to a real printer.
- `backend/update_hold.py` holds printer writes while Deja Vu1 restarts for an update. Updates never wait for a print: the printer runs its file by itself.

## Modules and switches

`backend/modules.py` has a `REGISTRY` list. A disabled module's routes answer 403. Background automation, queue advancement, camera capture, time-lapse and filament deduction are gated too. An in-flight request cannot be recalled. `ar_preview` is browser-only. Pairing is always on. `generated/switches.md` lists every switch with its default. Tester mode is opt-in (`TESTER_ALWAYS_ON = False`): off until the person switches it on in Settings.

## Storage

Plain JSON and files under `backend/data/` (change it with `DEJAVU_DATA_DIR`): maintenance logs, module toggles, filament inventory, notification settings, paired devices, registered printers, automation rules, the queue, the file library, thumbnails and time-lapse frames. No database. Each file is created on first use and regenerated if deleted. The folder is git-ignored. Updates never touch it. `storage.save_json` writes through a temporary file and `os.replace`.

## Security design

There is no login. Protection lives in `backend/app.py`, `backend/pairing.py`, `backend/access_log.py` and `backend/security_headers.py`:

- A Host-header allowlist answers 421 for an unknown name (stops DNS rebinding). `DEJAVU_ALLOWED_HOSTS` extends it.
- POSTs and the WebSocket check `Sec-Fetch-Site` and Origin and answer 403 to a cross-site request.
- Anti-framing headers and a Content-Security-Policy. A page has no inline handler and no inline script (a markup string with an `on...=` attribute fails `tests/test_security.py`; use a `data-` attribute and a listener).
- Who may use it is `pairing.mode()`: `anyone`, `paired` or `this_computer` (Settings, Security). A route that is not for every device checks `_this_computer()` or `_device()`.
- A new GET route must change nothing the person set (`tools/security-audit.py` checks). Never add an exception keyed on a request header.
- Everything that reaches `innerHTML` goes through `esc()`. Colours from files are validated server-side because they end up in style attributes.

## Frontend

- `frontend/index.html` is the page's markup (large: search it, do not read it whole). `theme-boot.js` and `i18n.js` load in the head. Then `app.js` and its six parts (`app-shell.js`, `app-modules.js`, `app-print.js`, `app-extras.js`, `app-demo.js`, `app-start.js`) share globals, followed by one script per feature in a fixed order, the one in `index.html`. A test pins it, so a new script changes the test in the same commit.
- Stylesheets also load in a pinned order. `theme.css` loads late, so its reduced-transparency and increased-contrast blocks repeat overrides with selectors at least as specific as the rules they override.
- English is the source language. Words stay in the page files and the scripts. `i18n.js` puts a language's words on the page from `frontend/strings/<code>.json`. Never edit those JSON files by hand: `python3 tools/i18n.py` writes `en.json` and runs a translation round (`docs/translating.md`). Write a whole sentence as one string.
- `frontend/` is published as the product page and the online demo (`frontend/demo/` holds the recorded answers of three simulated printers, made by `tools/online-demo/record.py`; `demo-*.js` add the parts a visitor can run). A new or changed route needs a new recording.
- `frontend/welcome.html` is the product page. The install lines in it must stay identical to the README's (`backend/paste_blocks.py` is the source and `tests/test_install_blocks.py` checks). `frontend/install.ps1` and `frontend/install.sh` are what those lines run; they are published with the page.

## Slicing

Deja Vu1 does not slice. It prepares a plate (placing, turning, cutting, giving each object a head), then runs Snapmaker Orca as a separate program. `backend/slicer_bridge.py` starts the engine and reads its exit code and output. `backend/slicer_working.py` holds the working profile. `backend/engine_installer.py` downloads Snapmaker's own release and checks it against a pinned SHA-256. `backend/engine_support.py` says which builds have a recorded run (an engine build is "Tested" only with one). `slicing.md` has the detail and the failure table.

## Updates and the launcher

`start.py` is the launcher (it starts the server and opens the app's window or the browser). `start-windows.bat`, `start-mac.command` and `start-linux.sh` start it by double-click. `backend/app_updates.py` downloads the release ZIP, replaces the program files in place and restarts through the launcher. The data folder is left alone. It writes files from the folders `backend/`, `frontend/`, `docs/` and `onprinter/` and a short list of root files only. A name aimed outside the app folder is refused. `run-and-update.md` has the user-facing steps.

## The printer's own screen

`onprinter/` holds the screen program (`dvscreen/`), its scripts and two installers (`install-from-computer.py` and `install-on-printer.py`). `backend/on_printer.py` is the computer side. It needs Root Access on the printer and puts about 20 MB under `/userdata/dejavu1`. A keeper program supervises it. Snapmaker's own screen comes back on a restart unless the person chose to keep Deja Vu1. Status: Stand-in (`status-and-evidence.md`).

## Tests and stand-ins

- `tests/` is unittest (more than 270 files). `tests/fake_moonraker.py` is a Moonraker stand-in built from Moonraker's source. `tools/stand-in-printer.py` and `tools/stand-in-engine.py` run stand-ins for a person.
- Browser checks drive Chromium through Playwright for Node (`tools/*.js`). Each test that needs them skips, not fails, where Node, Playwright or Chromium is missing. GitHub's runs have Node but not Playwright.
- The whole suite takes a long time. Run one module with `python3 -m unittest tests.test_api`. `tools/test-chunks.py` runs the suite in parallel parts. `contributing.md` has the commands.

## Where to look

| To change or explain | Look at |
|---|---|
| A route's answer | `generated/routes.md`, then `backend/app_get.py`, `app_post.py` and the tables in `app_shared.py` |
| What a printer reports | `backend/moonraker_client.py`, `backend/mock_moonraker.py` |
| Confirm Print | `backend/print_gate.py`, `frontend/workshop-camera.js` |
| Controls held while printing | `backend/printer_control.py`, `backend/control_safety.py` |
| The assistant's limits | `backend/ai_assistant.py`, `backend/ai_providers.py`, `backend/ai_vault.py`, `backend/ai_watch_policy.py` |
| Error codes | `backend/error_codes.py`, `backend/error_guides.py`, the table in `backend/reference/u1_error_codes.json` |
| Who may use it | `backend/pairing.py`, `backend/access_log.py`, `backend/security_headers.py` |
| A module switch | `backend/modules.py` and `generated/switches.md` |
| Installing and updating | `frontend/install.ps1`, `frontend/install.sh`, `start.py`, `backend/start_icon.py`, `backend/app_updates.py`, `backend/paste_blocks.py` |
| Slicing | `backend/slicer_bridge.py`, `backend/slicer_working.py`, `backend/engine_installer.py` |
| The printer's screen | `onprinter/`, `backend/on_printer.py` |
| A word on screen | The page file or script that holds it. Then `python3 tools/i18n.py` for translations. |
| Anything else | `generated/code-map.md`, then `grep -rn "<term>" backend frontend` |

## Invariants to keep

1. No invented figures: with no printer and demo data off, every data route answers exactly `{"connected": false, "demo": false}`.
2. Demo data does not reach a real printer: demo and sandbox hooks start with `_sim()`.
3. Switched-off modules answer 403 and their background work stops.
4. A refused command is shown as refused, with the reason.
5. Updates never wait for a print.
6. Nothing leaves the computer unless the person set up a service that needs it. `docs/privacy.md` lists every outside address and a test checks the list against the code.
7. A page has no inline handler and no inline script. Escape everything that reaches `innerHTML`.
8. Keep `docs/testing.md` honest: Real U1, stand-in and not built are different things.
