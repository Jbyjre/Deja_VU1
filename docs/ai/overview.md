# What Deja Vu1 is

Read this when: a person asks what Deja Vu1 is, what it can do, whether it fits their printer or computer, who made it, or how it is licensed.

## Fact sheet

| Item | Value | Source |
|---|---|---|
| Name | Deja Vu1 (repository `Jbyjre/Deja_VU1`) | `README.md` |
| Purpose | The person's own AI, a new printer screen and a filament colour checker for the Snapmaker U1, with a dashboard and slicer around them | `README.md` |
| Licence | MIT, copyright 2026 Jbyjre | `LICENSE` |
| Backend | Python 3.8 or newer, standard library only, no packages | `README.md`, `docs/technical-overview.md` |
| Front end | Plain HTML, CSS and JavaScript, no framework, no build step, no CDN; fonts ship with the app | `docs/technical-overview.md` |
| Where it runs | The person's own Windows, macOS or Linux computer, or a suitable Raspberry Pi | `docs/getting-started.md` |
| How it is opened | A browser at `http://localhost:8000`, an installed app window, or a phone on the same network | `docs/getting-started.md` |
| Port | 8000 for the dashboard. By default the server listens on all network interfaces so a phone can reach it; with Settings > Security set to this computer only, on `127.0.0.1` | `backend/app.py`, `docs/getting-started.md` |
| Printer link | Moonraker on port 7125: a WebSocket for live state, HTTP for commands and files | `docs/technical-overview.md`, `docs/real-printer.md` |
| Printers | Up to 12 in the registry | `backend/fleet.py` |
| Slicing engine | Snapmaker Orca (AGPL-3.0), a separate program that Deja Vu1 runs; it can download Snapmaker's own release | `docs/engine-support.md` |
| Data | Plain JSON and files in `backend/data/` inside the installation folder | `docs/how-it-runs.md` |
| Account or cloud | None. Nothing is sent to the people who make it | `docs/how-it-runs.md`, `docs/privacy.md` |
| Login | None. Anyone who can reach port 8000 on that computer can use it | `docs/security.md` |
| Languages | Ten; nine are machine translated and not yet read by a native speaker | `docs/translating.md` |
| Error codes | 413 of Snapmaker's, with Snapmaker's own text (read 21 November 2026) | `docs/error-codes.md` |

## What it does

Labels follow `docs/testing.md`: Real U1, Stand-in, Not built. See `status-and-evidence.md` for the evidence behind each.

- An optional AI assistant on a short lead: it asks for named steps, the server checks each one, it can open Confirm Print and cannot press Start. Nothing in the app needs it. The person connects a model on their own computer or a key from one of 29 services. Real U1 with one provider.
- A printer-screen app: Deja Vu1 can also run on the U1's own 480 by 320 touchscreen, in ten looks, with a way back to Snapmaker's screen. It needs Root Access on the printer. Real U1 (`docs/on-printer.md`).
- A filament colour checker: an AS7341 sensor and a Raspberry Pi Pico W in a printed holder on the side of the U1 read the colour of the loaded filament; Confirm Print warns when it is not the colour the file asks for. The holder, the program and a seven-step setup window are included. It advises and does not block. Real U1.
- A slicer on the U1's plate: place, turn, cut and paint models, give each part a head (T0 to T3), choose from 122 print settings with a note beside each, use per-head layer heights, calibration towers and print-by-object, and look at the result layer by layer. It slices with Snapmaker Orca. STL, 3MF, OBJ and STEP load; projects from eight slicers open and convert. Real U1; the engine builds with a recorded run are listed in `docs/engine-support.md`.
- One screen for every printer: cards for up to 12 printers; what needs attention sits at the top: a fault, a paused print, a finished plate, upkeep that is due. Real U1 for one printer; more printers are Stand-in.
- Live readings and a 3D twin: the four extruders, the bed, the chamber, fans, lights and the print job update about four times a second. The twin follows the printer's head and draws the print layer by layer from the G-code. Real U1.
- Confirm Print: before a print starts it reads the file and the printer together: moves outside the 270 mm build volume (with line numbers), the heads and temperatures the file uses, the colour loaded in each head, spool weight, overdue care and whether the bed is clear. It blocks, warns or clears in words, and the server checks again when Start is pressed. It does not lock the person out: Print anyway starts the job when they mean it. Real U1. It also shows what the colour changes cost (head changes, prime tower grams, money).
- First layer check: after layer one, the printer's camera picture is compared with where the file puts each colour. It reports two spools swapped, a wrong colour, a head that printed nothing or a missing piece, leaves out what the print head covers, says when it cannot tell, and can pause the print (never in Watch-only mode). The camera is set up once with four printed shapes. It is arithmetic on the person's computer, with no AI service. Real U1; also a bench of 576 drawn first layers (`docs/layer-check.md`).
- Black box: keeps the last 45 seconds of camera pictures and readings before a print pauses, fails, is cancelled or reports a problem, says what the readings show, counts which head was in use, and saves a recording as one web page. Real U1 (`docs/when-a-print-stops.md`).
- Print only the rest: writes a new sliced file with only the layers above the height that is still good, to print and glue on. It refuses print-by-object files, spiral vases, files without layer marks and prime towers that end too low. Real U1; a separate reader also checks each file in the tests.
- Sounds and radio: tunes, spoken alerts and quiet hours on each device that has the page open, and internet radio (`docs/sounds-and-radio.md`).
- In a terminal: `python3 start.py --terminal` for a full screen, or one command such as `status`, `check FILE` or `rest FILE --height 42.5`, with exit codes for scripts (`docs/terminal.md`). Real U1.
- A connection for other AI apps: `python3 start.py --mcp` speaks the Model Context Protocol. Off by default; it reads, or also does small safe things, and does not heat, cancel or start a print (`docs/ai-apps.md`).
- File checks without the app: `tools/check-gcode.py`, from the source code, runs Confirm Print's file checks on a sliced file, and `action.yml` runs them as a GitHub Action in the person's own repository. Stand-in: the Action has not run on GitHub (`docs/check-gcode.md`).
- Files and queue: a library with folders, the printer's own files, a print queue, and Send to phone. Real U1 for upload, library and queue.
- Control: Pause, resume, cancel, speed, skip one object, home, move, temperatures, fans, light, the G-code console, Halt and Restart firmware. Controls that could harm a running print are held while it runs, each with its reason. Real U1.
- Watch-only mode: the server refuses every command to the printer (pause, resume, cancel, temperatures, home, G-code, start, uploads). Reads, the camera and Halt still work. Real U1.
- Camera and time-lapse: live view, snapshots, and time-lapses saved on the computer. Real U1.
- Error codes: type or receive a code such as `0002-0523-0000-0038` and get Snapmaker's explanation, guide and video. The table is read from Snapmaker's wiki. A real U1 raised a dirty-bed pause and the Halt shutdown on 22 November 2026 and the logbook recorded both (`docs/error-codes.md`). Real U1.
- Upkeep: Maintenance counted in print hours, a logbook, each head's wear, the bed mesh kept with its date, a filament inventory and print cost from the person's own prices. Real U1.
- Alerts: ntfy, Discord or Telegram, a WLED light strip, and Home Assistant sensors (28). Home Assistant has been used for real; the WLED strip is Stand-in.
- Phone and away: open the dashboard from a phone on the same network by scanning a QR code. Away from home through Tailscale. Tailscale is Stand-in.
- Plugins, automations, Farm and Sandbox views: farm and Sandbox with several printers are Stand-in. The dock rings and spool scales are Not built (`docs/hardware-modules.md`).

## What it is not

- It is not firmware, and the dashboard installs nothing on the printer. The optional printer-screen app is the one thing that is copied to the printer, and only when the person chooses it.
- It is not a cloud service. A computer the person owns runs it, and the online demo on the product page runs three made-up printers in the browser and does not connect to a real one.
- It does not replace Snapmaker's own screen or firmware. The printer-screen app has a **Back to Snapmaker's screen** control, and **Put it on my printer** keeps Deja Vu1's screen through restarts (until a firmware update removes the start-up file), while **Only until the next restart** is a trial that a restart undoes.
- It is not protected by a login. Its protection is a host-name allowlist, an Origin check on every command, anti-framing headers and a Content-Security-Policy. `docs/security.md` is the threat model, including what it does not protect against.
- It is not a safety system. The printer runs its own file by itself; Confirm Print is advice that the person can overrule.
- It is not an official Snapmaker product. The README says so in one line: "Independent project. Not made or endorsed by Snapmaker."
- It is not built for other printers. Any printer that runs Klipper with Moonraker connects, and its card says "other Klipper printer", but the slicer, mixed layer heights and the converter target the U1's presets, and the U1-only parts (dock sensors, loaded-filament colours, the twin) stay empty. Only a stand-in has played such a printer (`docs/real-printer.md`).

## Printers and firmware

- Snapmaker U1 on stock firmware 2.1.2: Real U1 (22 November 2026).
- Other U1 firmware versions, and the community Extended Firmware: Stand-in. `docs/real-printer.md` lists where printers can differ.
- Other Klipper printers: Stand-in, as above.

## Computers

- Windows: the README says Windows 10 or 11. `docs/testing.md` records the real-U1 run and the engine install on Windows 11. Windows 10 has no record of its own. The install line is also run on Windows 11 for ARM and Windows Server 2022 and 2025 (`tools/install-check.py`).
- macOS: installing, opening, repairing and updating run on GitHub's Macs (macOS 15 on Intel and Apple chips, macOS 26 and 27). Setup with a stand-in printer, the slicing engine and every screen in Safari ran there too. No run with a real printer from a Mac is recorded.
- Linux: the automated suite runs on Linux on Python 3.8, 3.10, 3.12, 3.13, 3.14 and 3.15 before every merge and release.
- Raspberry Pi: named in the README and `docs/getting-started.md`; no record of a real run. The install line runs on Ubuntu 24.04 for ARM, the same kind of processor. Snapmaker publishes no ARM build of its slicing engine (`slicing.md`).

## Who made it and how

Deja Vu1 is an independent project by an individual developer (GitHub user Jbyjre). It took part in Phase 1 of the Snapmaker Innovation Fund and received the U1 hardware sponsorship; the printer arrived on 31 October 2026. Every change is in the public git history. `CREDITS.md` says how it is written and lists every project Deja Vu1 talks to, ships or builds on, with each licence.

Deja Vu1 is MIT. GPL and AGPL code from other projects is not copied into it.
