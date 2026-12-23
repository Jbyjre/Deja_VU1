# Technical overview

A ten-minute read for a reviewer: the parts of Deja Vu1, how it talks to a Snapmaker U1, where every figure
on screen comes from, how it fails safely, how it is tested and what has run on a real printer. Each section
links to the longer document. Written for release 0.20.72 and checked against the code on 12 December 2026.

![By the numbers: 4632 automated tests, a 250 ms server loop target, 12 printers on one dashboard, 0 packages to install beyond Python, 7 maintenance tasks, 28 Home Assistant sensors, 27 printers in the farm sandbox, and the 270 mm per axis U1 build volume its files are checked against](img/explainer-by-the-numbers.jpg)

## The parts

| Part | What it is | Where |
|---|---|---|
| The server | One Python program, standard library only (no packages). It serves the page, keeps the printers' state, checks files and runs the slicing engine. A hand-written WebSocket pushes live state to every open page. | `backend/app.py` and one module per feature |
| The printer link | A Moonraker client: a WebSocket that subscribes to Klipper's objects for live state, HTTP for commands and files. Up to 12 printers. | `backend/moonraker_client.py`, `backend/fleet.py` |
| The page | Plain HTML, CSS and JavaScript with no framework and no build step. The 3D twin and the Slicer's plate draw with WebGL directly. Fonts ship with the app; nothing loads from a CDN. | `frontend/` |
| The slicing engine | Snapmaker Orca, installed by Deja Vu1 into its own folder (kept apart from any copy you have) or a copy you point it at. Deja Vu1 writes the profile, runs the engine as a separate program at low priority and reads the G-code back. | `backend/engine_installer.py`, `backend/slicer_bridge.py` |
| Your data | Plain JSON and files in `backend/data/` on your computer. Updates never touch it. | `backend/storage.py` |

A start is `python3 start.py` (or a double-click launcher); the dashboard opens at `http://localhost:8000`.
[How it runs](how-it-runs.md) covers what it needs from the computer, what runs and when, and how it stops.

## How it talks to the U1

The U1 runs Klipper with Moonraker in front of it. Deja Vu1 connects to Moonraker's public API and nothing
else on the printer:

- **Live state.** One WebSocket per printer subscribes to the objects the dashboard shows (the four
  extruders, the bed, the chamber, the print job, fans, lights, filament sensors). Klipper sends
  subscribed updates every 0.25 s, so the server's live loop runs on the same 250 ms rhythm
  (`backend/live_feed.py`).
- **Commands.** Pause, resume, cancel, temperatures, moves, the head map for a print and G-code from the
  Console go over Moonraker's HTTP API. The server answers with what the printer reported back. A
  refused command shows as refused, in the printer's words.
- **Files and the camera.** Uploads, the printer's own file list and time-lapses through Moonraker's file
  manager; the camera through the stream address the printer offers.
- **Halt** sends Klipper's emergency stop and then offers Restart firmware, which the server refuses
  unless the printer reports an error.

Watch-only mode makes the server refuse every write to a real printer; reads, the camera and Halt still go
through. [Connecting a real printer](real-printer.md) has the details and the firmware versions seen.

## Where each figure comes from

Deja Vu1 does not invent numbers. With no printer connected and demo data off, every data route answers
exactly `{"connected": false, "demo": false}` and the screens show empty states, never zeroes.

| On screen | Comes from |
|---|---|
| Temperatures, progress, layer, the head on the toolhead, fan and light states | The printer, as Moonraker reports them |
| The loaded colour and material of each head | The printer's report; with the colour checker set up, also its fresh measured reading, labelled as measured |
| Time left | The printer's own figure when it gives one; otherwise worked out from progress and labelled as an estimate, with a line saying where it came from |
| A file's time, filament, heads, colours and moves | Read from the G-code itself (`backend/gcode_tools.py`), or from a sliced project's `slice_info.config` |
| Cost | Your own prices (Settings, Print cost) times the file's grams and hours |
| A time corrected by history | This printer's own finished prints compared with their estimates, shown only once three exist |
| Bed temperature advice, bonding advice, care intervals | Snapmaker's published tables and guides, each named in the app beside the advice |
| Demo printers | A simulation, labelled on every panel, that never reaches a real printer (every demo and sandbox hook starts with `_sim()`) |

## How it fails safely

- **Confirm Print** reads the file and the printer together before a print: the 270 mm build volume, the
  heads and temperatures the file uses (with line numbers), the colour loaded in each head, spool weight,
  overdue care and whether the bed is clear. It blocks, warns or clears, in words. The server runs the
  same check again when Start is pressed, even from a phone, so a dialog drawn earlier cannot let a
  changed state through.
- **Controls that could hurt a print are held while it runs**, each with its reason beside it, and the
  nozzle is kept off the bed.
- **The AI assistant works on a short lead.** It asks for named steps and the server checks each one
  (heater limits, the printer's size, no moves before homing, the nozzle 2 mm off the bed). It can open
  Confirm Print and cannot press Start. Nothing in the app needs it.
- **The first layer check only looks.** It pauses a print only if you turn that on, never cancels, and says "cannot
  tell" for a colour it cannot see against the plate.
- **A finished-later file is written, then checked by the same rules as any other.** Print only the rest follows the skipped
  layers to know each head's temperature, retraction and pressure advance, refuses what it cannot move safely, and
  its output goes through the pre-flight and Confirm Print.
- **Another AI app gets less than the built-in assistant.** It is off until the owner chooses, and heating, pushing filament,
  cancelling and starting are refused whatever it asks.
- **A lost link says so.** The connection orb on every screen shows live, slow, quiet or offline with the
  measured delay, and the 3D twin's quiet line says how old its reading is.
- **Updates never wait for a print.** The printer runs its file by itself; Deja Vu1 holds printer writes
  while it restarts.
- **On the network** there is no login. Protection is a host-name allowlist (which stops DNS rebinding),
  an Origin check on every command, anti-framing headers and a Content-Security-Policy with no inline
  scripts. Settings, Security chooses who may use it: any device on your network, this computer and
  paired devices, or only this computer. [Security](security.md) is the threat model, including what it
  does not protect against.
- **Nothing leaves the computer unless you start it.** No analytics, no crash reports, no account. A test
  fails when the code can reach an address that [What leaves this computer](privacy.md) does not list.

## How it is tested

- **The automated suite:** Python's `unittest`, over 4,000 tests. API tests start the real server on a
  spare port. Printers are simulated or answered by `tests/fake_moonraker.py`, a Moonraker stand-in
  built from Moonraker's source, so no test needs a printer (the app itself runs on a real U1: [testing](testing.md)). GitHub Actions runs the suite on
  Python 3.8, 3.10, 3.12 and 3.13 before every merge and every release.
- **Browser checks:** tools in `tools/*-check.js` drive Chromium through each feature on demo data at
  1366 px and 390 px, in light and dark; `tools/browser-walk.js` opens every place and part and plants
  script payloads in names to prove they show as text; `tools/text-audit.js` fails on text that is
  clipped, overlapping or too small. They run where Node, Playwright and Chromium are installed and skip
  elsewhere.
- **The first layer check:** `tools/layer-check-bench.py` draws 576 first layers (colours, lights, plates and planted
  faults) and fails on a false alarm or a silent miss. [The guide](layer-check.md) has the last results and every number
  the check uses.
- **The real engine:** `tools/engine-selftest.py` slices with the installed engine on your own computer.

The dated results, the test count of the latest full run and every failure and what was done about it are in
[What has been tested](testing.md).

## What has run on a real U1

The measured run was on 22 November 2026, on a U1 with stock firmware 2.1.2, checked against the printer's own
readings and the camera: adding it, live readings and the 3D twin, slicing on Windows, a two-colour print that ran
to the end through Confirm Print, pause, resume, speed, skipping one object, cancel, Halt (the printer in shutdown
within 0.2 s) and Restart firmware, Watch-only mode, the camera and time-lapses, the Printer page controls and the AI
assistant. Every part that works with the printer has been run on that U1 since, the first layer check, Print only
the rest, the black box, the printer's own screen, the colour checker and printer care included. WLED light strips are
the one exception. [What has been tested](testing.md) keeps the dated record, and [photos](evidence/README.md) show it.

Slicing engines run for real: Snapmaker_Orca 02.08.01.55 and OrcaSlicer 2.4.2 on Linux, and Snapmaker
Orca v2.4.1 on Linux and Windows.

## Reading the code

| To see | Open |
|---|---|
| The route tables and the security checks | `backend/app.py` (its GET and POST answers in `app_get.py` and `app_post.py`) |
| Confirm Print | `backend/print_gate.py` |
| The first layer check | `backend/layer_check.py` (the judgement) and `backend/layer_watch.py` (camera, setup, pause) |
| The black box | `backend/black_box.py`, `frontend/black-box.js` |
| Print only the rest | `backend/finish_print.py`; the independent reader is `tests/finish_print_reader.py` |
| The terminal and the AI app connection | `backend/terminal.py`; `backend/mcp_server.py` and `backend/ai_bridge.py` |
| The file checks on their own | `tools/check-gcode.py`, `action.yml` |
| The printer's own screen | `onprinter/` |
| The printer link | `backend/moonraker_client.py`; the simulated printers in `backend/mock_moonraker.py` share its interface |
| The Slicer | `frontend/slicer*.js`, `backend/slicer_bridge.py` |
| The 3D twin | `frontend/twin3d-part1.js`, `frontend/twin3d.js` |
| A map of everything | [Architecture](architecture.md) |

Deja Vu1 is MIT licensed. It is written with the help of an AI coding assistant,
[Claude Code](https://claude.com/claude-code), and every change is in the public history.
[CREDITS.md](../CREDITS.md) lists every project it talks to or learned file formats from, with its licence.
