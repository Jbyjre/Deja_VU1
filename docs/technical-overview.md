# Technical overview

This is a ten-minute read about how Deja Vu1 is put together: its parts, how it talks to a Snapmaker U1, where each figure on the screen comes from, how it fails safely, how it's tested and what has run on a real printer. Each section links to the longer document. I wrote it for release 0.20.72 and checked it against the code on 12 December 2026.

![By the numbers: 4632 automated tests, a 250 ms server loop target, 12 printers on one dashboard, 0 packages to install beyond Python, 7 maintenance tasks, 28 Home Assistant sensors, 27 printers in the farm sandbox, and the 270 mm per axis U1 build volume its files are checked against](img/explainer-by-the-numbers.jpg)

## The parts

| Part | What it is | Where |
|---|---|---|
| The server | One Python program that only uses the standard library (no packages). It serves the page, keeps the printers' state, checks files and runs the slicing engine. A hand-written WebSocket sends live state to every open page. | `backend/app.py` and one module per feature |
| The printer link | A Moonraker client: a WebSocket that subscribes to Klipper's objects for live state, and HTTP for commands and files. Up to 12 printers. | `backend/moonraker_client.py`, `backend/fleet.py` |
| The page | Plain HTML, CSS and JavaScript without a framework or a build step. The 3D twin and the Slicer's plate draw with WebGL directly. Fonts come with the app, and nothing loads from a CDN. | `frontend/` |
| The slicing engine | Snapmaker Orca, installed by Deja Vu1 into its own folder (away from any copy you have), or a copy you point it at. Deja Vu1 writes the profile, runs the engine as a separate program at low priority and reads the G-code back. | `backend/engine_installer.py`, `backend/slicer_bridge.py` |
| Your data | Plain JSON and files in `backend/data/` on your computer. Updates never touch it. | `backend/storage.py` |

You start it with `python3 start.py` or a double-click launcher, and the dashboard opens at `http://localhost:8000`. [How it runs](how-it-runs.md) says what it needs from the computer, what runs when, and how it stops.

## How it talks to the U1

The U1 runs Klipper with Moonraker in front of it. Deja Vu1 uses Moonraker's public API and nothing else on the printer.

- **Live state.** One WebSocket per printer subscribes to what the dashboard shows (the four extruders, the bed, the chamber, the print job, fans, lights, filament sensors). Klipper sends those updates every 0.25 s, so the server's live loop runs at the same 250 ms (`backend/live_feed.py`).
- **Commands.** Pause, resume, cancel, temperatures, moves, the head map for a print and G-code from the Console go over Moonraker's HTTP API. The server answers with what the printer reported back, and if the printer refuses, you see that in its own words.
- **Files and the camera.** Uploads, the printer's file list and time-lapses go through Moonraker's file manager, and the camera through the stream address the printer offers.
- **Halt** sends Klipper's emergency stop. Then it offers Restart firmware, which the server only allows while the printer reports an error.

In watch-only mode the server refuses every write to a real printer. Reading, the camera and Halt still work. [Connecting a real printer](real-printer.md) has the details and the firmware versions I've seen.

## Where each figure comes from

Deja Vu1 doesn't make up numbers. With no printer connected and demo data off, every data route answers exactly `{"connected": false, "demo": false}`, and the screens are empty instead of full of zeroes.

| On screen | Comes from |
|---|---|
| Temperatures, progress, layer, the head on the toolhead, fan and light states | The printer, as Moonraker reports them |
| The loaded colour and material of each head | The printer's report and, if the colour checker is set up, its fresh reading, labelled as measured |
| Time left | The printer's own figure if it gives one. Otherwise it's worked out from progress, labelled as an estimate, with a line that says where it came from |
| A file's time, filament, heads, colours and moves | The G-code itself (`backend/gcode_tools.py`), or a sliced project's `slice_info.config` |
| Cost | Your own prices (Settings, Print cost) times the file's grams and hours |
| A time corrected by history | This printer's own finished prints compared with their estimates, once there are three |
| Bed temperature advice, bonding advice, care intervals | Snapmaker's published tables and guides, named next to the advice |
| Demo printers | A simulation, labelled on every panel, that never reaches a real printer (every demo and sandbox hook starts with `_sim()`) |

## How it fails safely

- **Confirm Print** compares the file with the printer before a print: the 270 mm build volume, the heads and temperatures the file uses (with line numbers), the colour in each head, spool weight, overdue care and whether the bed is clear. It blocks, warns or clears. When you press Start the server runs the same check again, even from a phone, so an old dialog can't let something through that has changed since.
- **Controls that could hurt a print wait while it runs**, and say why. The nozzle is kept off the bed.
- **The AI assistant** asks for named steps, and the server checks each one (heater limits, the printer's size, no moves before homing, the nozzle 2 mm off the bed). It can open Confirm Print but can't press Start.
- **Another AI app gets less than that.** It's off until you turn it on, and heating, pushing filament, cancelling and starting are always refused.
- **The first layer check** only pauses a print if you turn that on, and never cancels one. If it can't see a colour against the plate, it says "cannot tell".
- **Print only the rest** follows the skipped layers so it knows each head's temperature, retraction and pressure advance. It refuses what it can't move safely, and its file goes through the same checks as any other.
- **A lost link** shows on every screen. The connection orb says live, slow, quiet or offline with the measured delay, and the 3D twin says how old its reading is.
- **Updates never wait for a print**, because the printer runs its file by itself. Deja Vu1 holds back anything it would send to the printer while it restarts.
- **On the network** there's no login. A host-name allowlist (which stops DNS rebinding), an Origin check on every command, anti-framing headers and a Content-Security-Policy without inline scripts protect it. In Settings, Security you choose who may use it: any device on your network, this computer and paired devices, or only this computer. [Security](security.md) also says what it doesn't protect against.
- **Nothing leaves the computer unless you start it.** There are no analytics, crash reports or accounts. A test fails if the code can reach an address that [What leaves this computer](privacy.md) doesn't list.

## How it is tested

- **The test suite** has over 4,000 tests in Python's `unittest`. The API tests start the real server on a spare port. Printers are simulated or answered by `tests/fake_moonraker.py`, a Moonraker stand-in I wrote by following Moonraker's source, so no test needs a printer (the app itself runs on a real U1: [testing](testing.md)). GitHub Actions runs it on Python 3.8, 3.10, 3.12 and 3.13 before every merge and every release.
- **Browser checks.** The tools in `tools/*-check.js` drive Chromium through each feature on demo data at 1366 px and 390 px, in light and dark. `tools/browser-walk.js` opens every place and puts scripts into names to prove they show as text. `tools/text-audit.js` fails on text that's cut off, overlapping or too small. They're skipped where Node, Playwright or Chromium is missing.
- **The first layer check.** `tools/layer-check-bench.py` draws 576 first layers with different colours, lights, plates and faults, and fails on a false alarm or a silent miss. [The guide](layer-check.md) has the last results and every number it uses.
- **The real engine.** `tools/engine-selftest.py` slices with the engine that's installed on your own computer.

[What has been tested](testing.md) has the dated results, the test count of the latest full run, and every failure with what I did about it.

## What has run on a real U1

The measured run was on 22 November 2026, on a U1 with stock firmware 2.1.2, and I checked it against the printer's own readings and the camera. It covered adding the printer, live readings and the 3D twin, slicing on Windows, a two-colour print that ran to the end through Confirm Print, pause, resume, speed, skipping one object, cancel, Halt (the printer was in shutdown within 0.2 s) and Restart firmware, Watch-only mode, the
camera and time-lapses, the Printer page's controls and the AI assistant.

Every part that works with the printer has run on that U1 since then, including the first layer check, Print only the rest, the black box, the custom UI, the colour checker and printer care. WLED light strips are the one exception. [What has been tested](testing.md) has the dated record, and there are [photos](evidence/README.md).

The slicing engines I've run for real are Snapmaker_Orca 02.08.01.55 and OrcaSlicer 2.4.2 on Linux, and Snapmaker Orca v2.4.1 on Linux and Windows.

## Reading the code

| To see | Open |
|---|---|
| The route tables and the security checks | `backend/app.py` (its GET and POST answers in `app_get.py` and `app_post.py`) |
| Confirm Print | `backend/print_gate.py` |
| The first layer check | `backend/layer_check.py` (the judgement) and `backend/layer_watch.py` (camera, setup, pause) |
| The black box | `backend/black_box.py`, `frontend/black-box.js` |
| Print only the rest | `backend/finish_print.py`, and the independent reader in `tests/finish_print_reader.py` |
| The terminal and the AI app connection | `backend/terminal.py`, `backend/mcp_server.py` and `backend/ai_bridge.py` |
| The file checks on their own | `tools/check-gcode.py`, `action.yml` |
| The custom UI on the printer | `onprinter/` |
| The printer link | `backend/moonraker_client.py`. The simulated printers in `backend/mock_moonraker.py` share its interface |
| The Slicer | `frontend/slicer*.js`, `backend/slicer_bridge.py` |
| The 3D twin | `frontend/twin3d-part1.js`, `frontend/twin3d.js` |
| A map of everything | [Architecture](architecture.md) |

Deja Vu1 is MIT licensed. It's written with the help of an AI coding assistant, [Claude Code](https://claude.com/claude-code), and every change is in the public history. [CREDITS.md](../CREDITS.md) lists every project it talks to or learned file formats from, with its licence.
