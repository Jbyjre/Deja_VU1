# Check Deja Vu1 yourself

Deja Vu1 gives a Snapmaker U1 its own AI, a new touchscreen and a filament colour checker, with a dashboard and slicer around them. This page is for
someone reviewing it: where the project comes from, how to try it in ten minutes without a printer,
what is new since Phase 1 and what is not done. Facts carry a date. The record of what ran where is
[What has been tested](testing.md); the parts, the printer link and how it fails safely are on one page in
the [technical overview](technical-overview.md).

## Where it comes from

Deja Vu1 took part in Phase 1 of the Snapmaker Innovation Fund and received the U1 Hardware
Sponsorship. The printer arrived on 31 October 2026. This is the same project, continued: the author's
own prior work, MIT licensed. Much of the code is written with Claude Code under the author's
direction. [CREDITS.md](../CREDITS.md) lists everything Deja Vu1 talks to or builds on, and every
change is in the public git history.

Every part that works with the printer has been run on that U1, on stock firmware. WLED light strips are
the one exception. [Photos from the printer](evidence/README.md).

## Where to look for what

| If you want to judge | Start with | Then check it |
|---|---|---|
| What is new here | The [colour checker's results](colour-checker-benchmark.md): 22 real spools, 244 readings, before and after | `python3 tools/bench-score.py frontend/benchmark/bench-2026-12-22.json` gives the same figures from the raw counts |
| How it reaches a decision | [How Deja Vu1 decides](how-it-decides.md): the logic, where each number comes from and when it can't tell | Every part names its file and function |
| Whether the numbers were made to fit | [Three checks](colour-checker-benchmark.md#were-the-rules-made-to-fit-these-spools), one of which costs it a false alarm | The same command with `--held-out` |
| Whether it runs on a U1 | [What has been tested](testing.md) and [photos from the printer](evidence/README.md) | Dates, firmware and what the printer answered |
| What other makers can take | [Pieces that work on their own](../CONTRIBUTING.md): a stand-in U1, a G-code checker, the sensor's message format, an OrcaSlicer plugin | The first three run without the app |

## Ten minutes, no printer needed

1. **Press it.** The [online demo](https://deja-vu1.pages.dev/?demo) is the app's own screens with three made-up printers, in your
   browser. Its **Online demo** button lists seven things to try: the printer's new screen, a wrong spool, a part an AI designed,
   slicing a model, printing it, checking a first layer and breaking something. It says what needs the installed app.
2. **Run it.** Follow the [install steps](../README.md#install). You need Python 3.8 or newer and
   nothing else. Open <http://localhost:8000/?demo> for three simulated printers with no setup steps
   (or, from the dashboard, Settings, Advanced, **Show demo printers**).
3. **Add a pretend printer.** In a second terminal run `python3 tools/stand-in-printer.py`. It prints
   an address. Paste it under Printers, **Add a printer**. This is the Moonraker stand-in the test suite
   uses, so it answers like a printer and nothing it shows is a measurement.
4. **Try to get a bad file through Confirm Print.** In Files choose **Add sample files**, open
   `unsafe_example_purge_past_bed.gcode` and press **Print…**. Deja Vu1 refuses it and says why: the
   file moves outside the U1's 270 mm build volume. The server checks again at the moment a print
   starts, so a changed printer state cannot slip past a dialog that was drawn earlier.
5. **See the first layer check.** With demo data on, open the Printer page for Lenny, press **First layer**,
   then **Try a swapped spool**. Deja Vu1 names the two heads that are the wrong way round and marks every spot it
   judged. The plate is drawn by Deja Vu1, not photographed.
6. **Finish a print that failed.** With demo data on, open Files, pick `two_benchies_two_colours.gcode`, press **Print only
   the rest** and type 20 mm. Make the file, then open it: 140 layers, both heads primed, and the same file checks passed.
   Under Printer, **Black box**, press **Show an example** for the recording of a stop.
7. **Use it without a browser.** `python3 start.py --terminal --demo` draws the dashboard in the terminal, camera included.
   `python3 start.py --mcp` is the end an AI app talks to ([Your own AI app](ai-apps.md)).
8. **Run the checks.**

   ```bash
   python3 -m unittest discover tests     # the test suite
   python3 tools/layer-check-bench.py     # 576 drawn first layers; fails on a false alarm or a silent miss
   python3 tools/check-gcode.py frontend/demo/files/hex_coaster_three_colour.gcode
   node tools/browser-walk.js             # every screen and the main workflows in a real browser
   ```

   The browser walk needs Node, Playwright for Node and a Chromium. It starts its own server, opens
   every place in the sidebar at 1366 px and 390 px in light and dark, with and without demo data, and runs
   the workflows: importing a file, Confirm Print on every sample file, a slow answer arriving for an
   earlier file, the queue, opening a model, the slicer set-up card, phone pairing, and the colour
   sensor on the stand-in printer. It also plants script payloads in file names, printer names, spools and
   notes and checks they show as plain text. It fails on script errors, server errors, sideways scrolling
   and stray `undefined` or `NaN` text. `--axe` adds an automated accessibility check (WCAG 2.2 AA) and
   needs `npm install axe-core` first.

## What is new since Phase 1

Phase 1 (the entry of 5 August 2026) ran on simulated printers only.

| | Phase 1, 5 August 2026 | Now, 23 December 2026 |
|---|---|---|
| Runs on a real U1 | No, simulated printers | Yes, since November ([every run](testing.md)) |
| Colour checker | No sensor | Built, fitted and measured: 22 spools, 244 readings, [97 right in 100](colour-checker-benchmark.md) with four loaded |
| AI | No | Watches prints, designs parts, works the printer inside [limits](how-it-decides.md#your-ai) |
| The printer's own touchscreen | Snapmaker's | An optional new one in ten looks, with video |
| Slicing | Files sliced elsewhere | Snapmaker Orca's engine, built in |

The details, area by area:

| Area | Now (22 December 2026) | Where to look |
|---|---|---|
| Colour checker | Firmware for a Raspberry Pi Pico W with an AS7341 sensor (Wi-Fi or USB), a seven-step setup window, a versioned API, white-reference calibration, and the reading shown in Confirm Print, on the Filament screen and on a spool's card as advice that never blocks a start. Run on a real Pico W and AS7341 in a printed holder on the U1. | [colour-checker.md](colour-checker.md), [colour-sensor-api.md](colour-sensor-api.md) |
| AI assistant | Optional. Talks to the printer inside safety limits; nothing in the app needs it. Run on the real U1 (13 and 22 November) and through a paid API key (13 November). | [ai-assistant.md](ai-assistant.md) |
| The printer's own screen | An optional screen app for the U1's touchscreen, with a way back to Snapmaker's. Runs on a real U1; testing it there found faults that are now fixed. | [on-printer.md](on-printer.md) |
| Prepare, slice, inspect | A Slicer screen on the U1's own plate: models placed, turned, cut and given a head (by hand or by the colour each should be), 122 print settings with a note beside each, per-head layer heights, calibration towers, one object at a time, and a layer-by-layer Preview. It installs Snapmaker Orca for you and slices with it. Engine support is listed per build. | [slicing-and-models.md](slicing-and-models.md), [engine-support.md](engine-support.md) |
| Real printers | A Moonraker client: live state over a WebSocket, commands over HTTP, up to 12 printers, a watch-only mode that lets no write through. Run on a real U1 with stock firmware 2.1.2: adding it, live readings and the 3D twin, a two-colour print sliced in the app that ran to the end through Confirm Print, pause, resume, skipping one object, cancel, Halt and Restart firmware, Watch-only, the camera and time-lapses, the Printer page controls (live run of 22 November, dated detail in testing.md). | [testing.md](testing.md), [real-printer.md](real-printer.md) |
| Before a print | Confirm Print reads the file and the printer: moves outside the build volume, the loaded colour and material against the file, spool weight, bed clearance, overdue care. It blocks, warns or clears, and the server runs it again at the start. | [architecture.md](architecture.md) |
| After the first layer | The First layer check reads the print's G-code and looks through the printer's camera: swapped spools, a wrong colour, a missing or patchy part. It runs by itself after layer one and pauses only if you turn that on. No AI service. Run on a real U1; a bench of 576 drawn first layers has no false alarm and no silent miss. | [layer-check.md](layer-check.md) |
| When a print stops | The black box keeps the 45 seconds before a stop with the readings beside the pictures. Print only the rest writes a new file with the missing layers and hands over the heads, temperatures, retraction, fans and pressure advance; a separate reader compares it with the original move by move. Run on a real U1. | [when-a-print-stops.md](when-a-print-stops.md) |
| Other ways in | A terminal version and commands with exit codes for scripts, a connection for AI apps over MCP (off by default, it can never heat, cancel or start), sounds, spoken alerts and radio on any device. | [terminal.md](terminal.md), [ai-apps.md](ai-apps.md), [sounds-and-radio.md](sounds-and-radio.md) |
| Any sliced file | `tools/check-gcode.py` runs the same file checks from the command line, and a GitHub Action runs them on every push, so other projects can use them. | [check-gcode.md](check-gcode.md) |
| Files | Projects from Snapmaker Orca, OrcaSlicer, Bambu Studio, PrusaSlicer and other slicers on the computer (after you say yes), converted to the U1 as they open; a library with folders; the printer's own files; Send to phone. | [slicing-and-models.md](slicing-and-models.md) |
| Care | Each head's wear, the bed mesh kept with its date and compared with the last, calibration helpers, errors explained from Snapmaker's table, and controls that are held while a print runs. Run on a real U1. | [testing.md](testing.md) |
| Languages and looks | English, Spanish, German, French, Italian, Brazilian Portuguese, Simplified and Traditional Chinese, Japanese and Korean (written by an AI, not yet read by a native speaker); Glass, Workbench and Control room looks in light and dark; status colours that do not rely on red and green. | [translating.md](translating.md) |
| Checks | The test suite on Python 3.8, 3.10, 3.12 and 3.13, a browser walk of every place and workflow, an automated accessibility check (WCAG 2.2 AA) and script-injection probes. Dated results are in testing.md. | [testing.md](testing.md) |

## What is not done

These are the limits as of 22 December 2026.

- **The colour checker mixes up near shades.** Azure and cyan are the pair it gets wrong; the rest is in
  [the benchmark](colour-checker-benchmark.md) (22 real spools, 22 December 2026). It gives advice and never blocks a start.
- **LED dock rings and spool scales.** Not built.
- **Other hardware and software.** macOS, Android AR, a second printer, the Extended Firmware, WLED and
  Tailscale are tested with stand-ins that the suite names. Spoolman, Home Assistant and go2rtc have also been
  used for real. The Windows
  engine ran for real on 22 November (its own arrange and orient crash there; the app does not use them).
- **Translations** have not been read by a native speaker.

If you find a claim that this page or the README cannot back up, please open an issue.
