# Check Deja Vu1 yourself

Deja Vu1 is a free dashboard and preparation workspace for Snapmaker U1 printers. This page is for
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

## Ten minutes, no printer needed

1. **Look at it.** The [online demo](https://deja-vu1.jmath1110.workers.dev/?demo) plays a recording
   of three simulated printers. It never connects to a printer.
2. **Run it.** Follow the [install steps](../README.md#install). You need Python 3.8 or newer and
   nothing else. Open the dashboard, then Settings, Advanced, **Show demo printers** for three simulated
   printers.
3. **Add a pretend printer.** In a second terminal run `python3 tools/stand-in-printer.py`. It prints
   an address. Paste it under Printers, **Add a printer**. This is the Moonraker stand-in the test suite
   uses, so it answers like a printer and nothing it shows is a measurement.
4. **Try to get a bad file through Confirm Print.** In Files choose **Add sample files**, open
   `unsafe_example_purge_past_bed.gcode` and press **Print…**. Deja Vu1 refuses it and says why: the
   file moves outside the U1's 270 mm build volume. The server checks again at the moment a print
   starts, so a changed printer state cannot slip past a dialog that was drawn earlier.
5. **Run the checks.**

   ```bash
   python3 -m unittest discover tests     # the test suite, about 15 minutes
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

| Area | Now (version 0.20.72, 12 December 2026) | Where to look |
|---|---|---|
| Real printers | A Moonraker client: live state over a WebSocket, commands over HTTP, up to 12 printers, a watch-only mode that lets no write through. Run on a real U1 with stock firmware 2.1.2: adding it, live readings and the 3D twin, a two-colour print sliced in the app that ran to the end through Confirm Print, pause, resume, skipping one object, cancel, Halt and Restart firmware, Watch-only, the camera and time-lapses, the Printer page controls (live run of 22 November, dated detail in testing.md). | [testing.md](testing.md), [real-printer.md](real-printer.md) |
| Before a print | Confirm Print reads the file and the printer: moves outside the build volume, the loaded colour and material against the file, spool weight, bed clearance, overdue care. It blocks, warns or clears, and the server runs it again at the start. | [architecture.md](architecture.md) |
| Prepare, slice, inspect | A Slicer screen on the U1's own plate: models placed, turned, cut and given a head (by hand or by the colour each should be), 122 print settings with a note beside each, per-head layer heights, calibration towers, one object at a time, and a layer-by-layer Preview. It installs Snapmaker Orca for you and slices with it. Engine support is listed per build. | [slicing-and-models.md](slicing-and-models.md), [engine-support.md](engine-support.md) |
| Files | Projects from Snapmaker Orca, OrcaSlicer, Bambu Studio, PrusaSlicer and other slicers on the computer (after you say yes), converted to the U1 as they open; a library with folders; the printer's own files; Send to phone. | [README](../README.md#what-you-can-do) |
| Care | Each head's wear, the bed mesh kept with its date and compared with the last, calibration helpers, errors explained from Snapmaker's table, and controls that are held while a print runs. Checked against the stand-in printer. | [testing.md](testing.md) |
| Languages and looks | English, Spanish, German, French, Italian, Brazilian Portuguese, Simplified and Traditional Chinese, Japanese and Korean (written by an AI, not yet read by a native speaker); Glass, Workbench and Control room looks in light and dark; status colours that do not rely on red and green. | [translating.md](translating.md) |
| Colour checker | Firmware for a Raspberry Pi Pico W with an AS7341 sensor (Wi-Fi or USB), a seven-step setup window, a versioned API, white-reference calibration, and the reading shown in Confirm Print, on the Filament screen and on a spool's card as advice that never blocks a start. Tested with a simulated Pico and sensor; not yet run on a real Pico W. | [colour-checker.md](colour-checker.md), [colour-sensor-api.md](colour-sensor-api.md) |
| AI assistant | Optional. Talks to the printer inside safety limits; nothing in the app needs it. Run on the real U1 (13 and 22 November) and through a paid API key (13 November). | [ai-assistant.md](ai-assistant.md) |
| Checks | The test suite on Python 3.8, 3.10, 3.12 and 3.13, a browser walk of every place and workflow, an automated accessibility check (WCAG 2.2 AA) and script-injection probes. Dated results are in testing.md. | [testing.md](testing.md) |

## What is not done

These are the limits as of 12 December 2026.

- **The colour checker on real parts.** The firmware, the setup window and the app's use of a reading run
  against a simulated Pico W and AS7341. No spool has been measured, so there is no accuracy figure.
- **LED dock rings and spool scales.** The on-screen states exist. The hardware does not.
- **Real runs on other systems.** macOS, Android AR, a second printer, the Extended Firmware, Spoolman,
  WLED, Home Assistant, go2rtc and Tailscale are tested with stand-ins that the suite names, not on the real
  thing. The Windows engine did run for real on 22 November (the engine's own arrange and orient crash
  there; the app does not use them).
- **What the live run on the real U1 did not cover** (firmware 2.1.2, 22 November): a link that drops
  during a move, two browser tabs at once, a real notification send, Backup restore, an update install,
  and the features built after that run (Head care, Calibrate, the bed mesh measure, a one-print head
  swap, Print on another U1, Library folders). Those run against the stand-in printer. The list is in
  testing.md.
- **Translations** have not been read by a native speaker.

If you find a claim that this page or the README cannot back up, please open an issue.
