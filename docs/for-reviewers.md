# Check Deja Vu1 yourself

This page is for you if you're reviewing Deja Vu1. It says where the project comes from, how to try it in ten minutes without a printer, what's new since Phase 1 and what isn't done. [What has been tested](testing.md) has the record of what ran where, and the [technical overview](technical-overview.md) explains the
parts and how it fails safely.

## Where it comes from

Deja Vu1 took part in Phase 1 of the Snapmaker Innovation Fund and received the U1 Hardware Sponsorship. The printer arrived on 31 October 2026. This is the same project, continued. It's the author's own prior work, under the MIT licence. [CREDITS.md](../CREDITS.md) says how it's made and lists everything
it talks to or builds on, and every change is in the public git history.

Every part that works with the printer has run on that U1 with stock firmware, except WLED light strips. Here are [photos from the printer](evidence/README.md).

## Where to look for what

| If you want to judge | Start with | Then check it |
|---|---|---|
| What's new here | The [colour checker's results](colour-checker-benchmark.md): 22 real spools, 244 readings, before and after | `python3 tools/bench-score.py frontend/benchmark/bench-2026-12-22.json` gives the same figures from the raw counts |
| How it reaches a decision | [How Deja Vu1 decides](how-it-decides.md): the logic, where each number comes from and when it can't tell | Every part names its file and function |
| Whether the numbers were made to fit | [Three checks](colour-checker-benchmark.md#were-the-rules-made-to-fit-these-spools), and one of them costs it a false alarm | The same command with `--held-out` |
| Whether it runs on a U1 | [What has been tested](testing.md) and [photos from the printer](evidence/README.md) | Dates, firmware and what the printer answered |
| What other makers can take | [Pieces that work on their own](../CONTRIBUTING.md): a stand-in U1, a G-code checker, the sensor's message format, an OrcaSlicer plugin | The first three run without the app |

## Ten minutes, no printer needed

1. Press it. The [online demo](https://deja-vu1.pages.dev/?demo) is the app's own screens in your browser, with three made-up printers. The **Online demo** button has seven things to try: the custom UI on the printer, a wrong spool, a part an AI designed, slicing a model, printing it, checking a first layer and breaking something. It tells you what needs the
   installed app.
2. Run it. Follow the [install steps](../README.md#install). You only need Python 3.8 or newer. Open <http://localhost:8000/?demo> for three simulated printers without any setup (or, from the dashboard, Settings, Advanced, **Show demo printers**).
3. Add a pretend printer. In a second terminal, run `python3 tools/stand-in-printer.py` and paste the address it prints under **Printer › All printers**. `--count 3` starts three of them. It's the Moonraker stand-in from the test suite, so it answers like a printer, but nothing it shows was measured.
4. Try to get a bad file through Confirm Print. In Files choose **Add sample files**, open `unsafe_example_purge_past_bed.gcode` and press **Print…**. Deja Vu1 refuses it, because the file moves outside the U1's 270 mm build volume. The server checks again at the moment a print starts, so it doesn't matter if the dialog is a few minutes old.
5. See the first layer check. With demo data on, open the Printer page for Lenny, press **First layer**, then **Try a swapped spool**. It names the two heads that are the wrong way round and marks every spot it judged. The plate in the picture is drawn, not photographed.
6. Finish a print that failed. With demo data on, open Files, pick `two_benchies_two_colours.gcode`, press **Print only the rest** and type 20 mm. Make the file and open it. It has 140 layers, both heads are primed, and it passed the same checks as any other file. For the recording of a stop, go to Printer, **Black box** and press **Show an example**.
7. Use it without a browser. `python3 start.py --terminal --demo` draws the dashboard in the terminal, camera included. `python3 start.py --mcp` is what an AI app connects to ([Your own AI app](ai-apps.md)).
8. Run the checks.

   ```bash
   python3 -m unittest discover tests     # the test suite
   python3 tools/layer-check-bench.py     # 576 drawn first layers; fails on a false alarm or a silent miss
   python3 tools/check-gcode.py frontend/demo/files/hex_coaster_three_colour.gcode
   node tools/browser-walk.js             # every screen and the main workflows in a real browser
   ```

   The browser walk needs Node, Playwright for Node and a Chromium. It starts its own server and opens every place in the sidebar at 1366 px and 390 px, in light and dark, with and without demo data. It also runs the main jobs: importing a file, Confirm Print on every sample file, a slow answer that arrives for an earlier file, the queue, opening a model, the slicer set-up card,
   phone pairing, and the colour sensor on the stand-in printer. It puts scripts into file names, printer names, spools and notes and checks that they show up as plain text. A script error, a server error, sideways scrolling or a stray `undefined` or `NaN` makes it fail. `--axe` adds an automated accessibility check (WCAG 2.2 AA) and needs `npm install axe-core` first.

## What is new since Phase 1

The Phase 1 entry of 5 August 2026 only ran on simulated printers.

| | Phase 1, 5 August 2026 | Now, 23 December 2026 |
|---|---|---|
| Runs on a real U1 | No, simulated printers | Yes, since November ([every run](testing.md)) |
| Colour checker | No sensor | Built, fitted and measured: 22 spools, 244 readings, [97 right in 100](colour-checker-benchmark.md) with four loaded |
| AI | No | Watches prints, designs parts, works the printer inside [limits](how-it-decides.md#your-ai) |
| The printer's own touchscreen | Snapmaker's | An optional custom UI in ten looks, with video |
| Slicing | Files sliced elsewhere | A full slicer, with Snapmaker Orca's engine built in |

And in more detail:

| Area | Now (22 December 2026) | Where to look |
|---|---|---|
| Colour checker | Firmware for a Raspberry Pi Pico W with an AS7341 sensor (Wi-Fi or USB), a setup window with seven steps, an API and white-reference calibration. Confirm Print, the Filament screen and a spool's card show the reading, and it doesn't block a start. It runs on a real Pico W and AS7341 in a printed holder on the U1. | [colour-checker.md](colour-checker.md), [colour-sensor-api.md](colour-sensor-api.md) |
| AI assistant | Optional. It can work the printer inside safety limits, and nothing in the app needs it. It ran on the real U1 (13 and 22 November) and through a paid API key (13 November). | [ai-assistant.md](ai-assistant.md) |
| The custom UI | An optional screen app for the U1's own touchscreen, with a way back to Snapmaker's. It runs on a real U1, and testing it there turned up faults that are fixed now. | [on-printer.md](on-printer.md) |
| The slicer | Place, turn, cut and paint models on the U1's own plate, 122 print settings with a note next to each, layer heights per head, calibration towers, one object at a time and a layer-by-layer preview. It installs Snapmaker Orca for you and slices with it. | [slicing-and-models.md](slicing-and-models.md), [engine-support.md](engine-support.md) |
| Real printers | Live readings over a WebSocket and commands over HTTP through Moonraker, for up to 12 printers, and a watch-only mode that lets no write through. On a real U1 with stock firmware 2.1.2 I ran the whole path: adding it, live readings and the 3D twin, a two-colour print that was sliced in the app and ran to the end, pause, resume, skipping one object, cancel, Halt and Restart firmware, Watch-only, the camera, time-lapses and the Printer page's controls. | [testing.md](testing.md), [real-printer.md](real-printer.md) |
| Before a print | Confirm Print compares the file with the printer: moves outside the build volume, loaded colours and materials, spool weight, whether the bed is clear, overdue care. It blocks, warns or clears, and the server runs it again at the start. | [architecture.md](architecture.md) |
| After the first layer | The first layer check compares the G-code with the printer's camera and looks for swapped spools, a wrong colour, and missing or patchy parts. It runs on its own after layer one and only pauses if you turn that on. It uses no AI service. It ran on a real U1, and 576 drawn first layers gave no false alarm and no silent miss. | [layer-check.md](layer-check.md) |
| When a print stops | The black box keeps the 45 seconds before a stop, pictures and readings together. Print only the rest writes a new file with the missing layers, and a separate reader compares it with the original move by move. Both ran on a real U1. | [when-a-print-stops.md](when-a-print-stops.md) |
| Other ways in | A terminal version, commands with exit codes for scripts, a connection for AI apps over MCP (off by default, and it can't heat, cancel or start), sounds, spoken alerts and radio. | [terminal.md](terminal.md), [ai-apps.md](ai-apps.md), [sounds-and-radio.md](sounds-and-radio.md) |
| Any sliced file | `tools/check-gcode.py` runs the same file checks from the command line, and a GitHub Action runs them on every push, so other projects can use them. | [check-gcode.md](check-gcode.md) |
| Files | Projects from Snapmaker Orca, OrcaSlicer, Bambu Studio, PrusaSlicer and other slicers on the computer (once you say yes), converted to the U1 as they open, a library with folders, the printer's own files and Send to phone. | [slicing-and-models.md](slicing-and-models.md) |
| Care | Each head's wear, the bed mesh with its date next to the last one, calibration helpers, errors explained from Snapmaker's table, and controls that wait while a print runs. It ran on a real U1. | [testing.md](testing.md) |
| Languages and looks | English, Spanish, German, French, Italian, Brazilian Portuguese, Simplified and Traditional Chinese, Japanese and Korean (machine translated, not yet read by a native speaker). Glass, Workbench and Control room looks in light and dark, with status colours that don't rely on red and green. | [translating.md](translating.md) |
| Checks | The test suite on Python 3.8, 3.10, 3.12, 3.13, 3.14 and 3.15, a browser walk of every place, an automated accessibility check (WCAG 2.2 AA) and script-injection probes. | [testing.md](testing.md) |

## What is not done

As of 22 December 2026:

- The colour checker mixes up near shades. Azure and cyan are the pair it gets wrong, and the rest is in [the benchmark](colour-checker-benchmark.md) (22 real spools, 22 December 2026).
- **LED dock rings and spool scales** aren't built.
- Some hardware and software I only tested with stand-ins: Android AR, a second printer, the Extended Firmware, WLED and Tailscale. Spoolman, Home Assistant and go2rtc have been used for real. The Windows engine ran for real on 22 November. Its own arrange and orient crash there, but the app doesn't use them. On a Mac I've only installed and opened the app, on GitHub's computers and without a printer.
- **The translations** haven't been read by a native speaker.

If you find a claim here or in the README that doesn't hold up, please open an issue.
