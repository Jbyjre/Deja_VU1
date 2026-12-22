# Status and evidence

Read this when: a person asks whether Deja Vu1 works, whether it has been tested, whether it runs on their computer or printer, or you are about to say that a feature works.

`docs/testing.md` is the dated record and the source for everything below. If this file and `docs/testing.md` disagree, `docs/testing.md` is right. It keeps three kinds of evidence apart, and these files use the same labels:

- **Real U1**: run on a real Snapmaker U1.
- **Stand-in**: run only against the automated test suite, a Moonraker stand-in, simulated printers, a stand-in program for an outside service, or a browser check against any of those.
- **Not built**: planned or still being built.

A claim with no label here describes the design, read from the code or a guide.

## What ran on a real U1

Snapmaker sponsored a U1 for the project through the Innovation Fund, and it arrived on 31 October 2026. It runs stock firmware, and Deja Vu1 ran on a Windows 11 computer on the same network.

**The live run of 22 November 2026**, about 13:30 to 17:05. Snapmaker U1 on firmware 2.1.2 (software 2.1.2.159_20261110113009) with four 0.4 mm heads, all loaded with PLA. Deja Vu1 0.20.37, installed from the download ZIP (not a git checkout), with demo data off: `/api/health` answered `connected` true and `demo` false. A script drove Google Chrome at 1366 x 800 and 390 x 844. Each result was checked against two other witnesses: the printer's own Moonraker readings, polled about four times a second by a recorder, and the camera.

| Area | What was seen |
|---|---|
| Readings and motion | Live readings matched the printer's own. Home all (twice) and Home X, Y and Z one at a time, with the twin and the camera side by side: the twin read "homing", then "on carriage", while the camera showed the head move. Four corner moves and the centre landed within 0.1 mm. Tool changes T0 to T3 took about 6 s each. Fan, light, speed, flow, Z nudge, extrude and retract (10 mm accepted), the G-code console, the bed mesh read and motors off worked. The nozzle reached 200 °C in 23 s and the bed 60 °C in 2 min 18 s. |
| Slicing on Windows | The Slicer's **Install engine** button installed Snapmaker Orca 2.4.1 in 4 min 3 s. It sliced 3DBenchy in 12.7 s and cubes. An unreadable file and a model bigger than the U1 were refused in words, with a **Scale to fit** button for the second. |
| Two prints to the end | A 20 mm cube, then a two-colour, two-object print (16 mm cubes on T0 and T1, 80 layers, 33 minutes estimated), each started through Confirm Print. The two-colour print finished 80 of 80 layers (1733 s of printing). The app showed Finished, the queue marked the bed as awaiting clearing, the maintenance count rose to 20 prints and Cost history recorded 9.6 g and $0.21. |
| Print control | Pause (the printer paused 3 s after the click), Resume (13 to 26 s from click to printing), speed 80 and 100 (read back as 0.8 and 1.0 within 3 s), cancel with its two-step button (cancelled within 3 s, heaters off about 10 s later), and skipping one object mid-print (the printer's own list showed it excluded, the app said "confirmed by the printer in 1239 ms", the camera showed that cube was never printed). |
| Halt and Watch-only | Halt put the printer in shutdown 0.13 s after the click and 0.15 s after the second H of H H. Restart firmware brought it back to Ready in 8 to 10 s, twice. Watch-only refused 11 kinds of command with HTTP 409 and the reason in words; the snapshot and the camera still answered and the printer did not change. |
| Refusals in words | Extruding more than 100 mm, speed 5 %, Home Z before X and Y ("Must home X and Y axes first"), skipping with nothing chosen, and a notification test with no channel set up. |
| Camera, files, records | Live view and snapshots. A time-lapse of 12 frames played in the browser. Upload, library and the G-code queue (add, reorder, remove, an STL refused in words). The Logbook wrote fault entries by itself, including the printer's own pause for a dirty bed and both Halts. |
| The assistant | With the Claude plan provider it read the printer correctly (about 21 s an answer, half a US cent to 2 cents), said so when it lacked data, refused to act in Advice mode and waited for approval in Ask mode. One Print watch picture check took 21 s. The saved Gemini provider answered "503 high demand" twice. The error guide explained the Halt code as not in Snapmaker's table. |
| Screens | Alt+1 to 8, G plus a letter, ?, Ctrl+J and H H. Three looks in light and dark at 1366 and 390 px with no sideways scroll. 21 screens in four variants with no bad text. Pressing Home all twice, and reloading the page mid-homing, caused no crash. |

**Earlier, 13 November 2026**, also on a real U1: adding the printer and connecting to it, live readings, the 3D twin, Confirm Print, pausing and cancelling, the camera and time-lapses, the Printer page controls, and the AI assistant, which also ran through a paid API key.

## Not verified on a real U1

Say these plainly when asked. None has a Real U1 label.

- A link that drops during a move, two browser tabs at once, a real notification send (no channel was set up), restoring a backup, installing an app update, and playing one of the printer's own time-lapse videos.
- The Colour, Farm, Sandbox, Plugins and Compare screens beyond opening them, and the Away from home card beyond opening it (Tailscale was not installed on that computer).
- How much plastic a 10 mm extrude moved, and Print watch running by itself over a whole print.
- The First layer check through a real U1's camera. On 22 December 2026 it judged 576 drawn pictures with no false alarm and no faulty layer passed as good (some came back "cannot tell"), and it runs against a stand-in printer.
- The colour-change cost line in Confirm Print, the warning for a bed set above 100 °C, and the file checker's GitHub Action, which has not run on GitHub.
- The Windows launcher, start at sign-in and the recovery paths. They are read from documentation and tested on Linux only.
- The engine's own arrange and orient steps crash on Windows (exit 3221225477; `tools/engine-selftest.py` passed 7 of 9 there). The app does not use them: the Slicer has its own arrange.
- Real-engine runs of painted models, cut models and projects with several plates. They ran against the stand-in engine, not Snapmaker Orca.
- Files on the printer, calibration helpers, printer announcements, the head swap and the command check: built against stand-ins made from Moonraker's and Klipper's published sources. Whether a real U1 answers the same way has not been seen (`docs/testing.md`, "In progress").
- Error codes follow the firmware's published source and a stand-in printer. A real U1 raised a dirty-bed pause and the Halt shutdown on 22 November 2026 and the Logbook recorded both. What the Printer screen showed for the pause was not recorded.
- Real-phone performance. Heavy models render slowly under software graphics (frame times were measured at 200,000 triangles in Chromium's software renderer).

## The printer's own screen

`docs/on-printer.md` describes Deja Vu1 running on the U1's 480 x 320 touchscreen and as a phone page the printer serves. Status: **Stand-in** for this release. It is built from Snapmaker's published files and tested against a simulated screen, a stand-in screen program and a stand-in printer state. Earlier versions ran on a real U1 and showed faults (more than one copy drawing, a screen that did not stay, messages that said a computer was needed) that this release fixes; the fixes have not been run there. It needs Root Access on the printer and about 20 MB under `/userdata/dejavu1`. The list of what only a real printer can confirm is at the end of that guide and in `docs/u1-test-guide.md`. Do not tell a person it works on their printer. Tell them what it is designed to do, what is untested, and how to go back (`run-and-update.md`, "Remove it").

## Hardware that is not built

- **The colour checker** (a Raspberry Pi Pico W with an AS7341 sensor, checking that the loaded spool is the right colour). Status: in progress. The two boards passed an arrival test on 25 November 2026 (the sensor answered, both LEDs lit, all eight bands changed). The firmware, its Wi-Fi route, the setup window, the calibration and the Confirm Print advice pass their tests against stand-in hardware and a model of the sensor. Not done: the firmware on a real Pico W, a real router, a printed holder and a bench run on real spools. No accuracy figure exists, so give none. Its advice never blocks a print start.
- **LED dock rings.** The on-screen states exist. The ring driver does not. A WLED strip the person already owns can show the same states.
- **Spool scales.** Planned after the colour checker.

## Computers

| System | Evidence |
|---|---|
| Windows 11 | Ran: the app, the engine install and a slice, and the live run of 22 November 2026. The launcher, start at sign-in and recovery paths are not verified there. |
| Windows 10 | No run recorded. The README names it as supported. Treat it as expected to work, not as tested. |
| macOS | Stand-in only: start-up files and launcher logic were checked against stand-ins. It has not run on a Mac. The Snapmaker Orca macOS build has not been run. |
| Linux | Ran: the automated suite runs here, and Snapmaker Orca was run for the first time on Ubuntu 24.04 on 22 November 2026 (`tools/engine-selftest.py` passed 9 of 9, and the Slicer sliced 3DBenchy through the real engine: 242 layers). |
| Raspberry Pi | No run recorded. Snapmaker publishes no ARM engine build, so the Slicer's managed engine does not install there. The dashboard alone needs only Python. |
| Python versions | The suite runs on Python 3.8, 3.10, 3.12 and 3.13 on GitHub Actions before each release is published. |

## Slicing engines

Deja Vu1 runs Snapmaker Orca as a separate program. Builds that have a recorded run: Snapmaker_Orca 02.08.01.55 (Linux), Snapmaker_Orca 01.10.01.50 (v2.4.1, the release the Slicer installs; Linux and Windows) and OrcaSlicer 2.4.2 (Linux). Any other build shows "Not tested" in the Slicer and still slices. The full table and the pinned checksums are in `slicing.md` and `docs/engine-support.md`.

## The automated checks

- The test suite has more than 4,000 tests. `docs/testing.md` gives the exact count, the date and the Python version of the last full run, and the README repeats it. Do not quote an exact figure from memory.
- Browser checks drive Chromium at 1366 px and 390 px, in light and dark, over every screen: the browser walk (`node tools/browser-walk.js`), text that does not fit (`tools/text-audit.js`), the page policy and accessibility (axe-core, WCAG 2.2 A and AA). An automated accessibility scan covers part of WCAG and does not replace a screen-reader test.
- Security: `tests/test_security.py` against the real server, `tools/security-audit.py` (asks every read route twice in an empty data folder and checks that the second round changes no file) and a Bandit scan of `backend/` with no finding at medium or high severity. `docs/security.md` is the threat model and lists what was not built.
- Stand-ins are built from each outside service's own published source or documentation: Moonraker, Spoolman, WLED, Home Assistant, Tailscale and go2rtc. They show that Deja Vu1 follows each service's published rules. They do not show that a real service or a real printer behaves the same way.
- Nine translations (Spanish, German, French, Italian, Brazilian Portuguese, Simplified and Traditional Chinese, Japanese and Korean) were written by an AI. No native speaker has read any of them yet, so they are first drafts. The checks cover completeness, placeholders and layout, not the quality of the language.

## How to word an answer

- "Does it work with my U1?" "It ran on a real U1 with stock firmware 2.1.2 on 22 November 2026, including a two-colour print that finished 80 of 80 layers. That is the only firmware and the only printer it has been run on. `docs/testing.md` has the dated record."
- "Does it work on a Raspberry Pi, Windows 10 or a Mac?" "No run on that system is recorded. The dashboard needs only Python 3.8 or newer, so it is expected to work, but that is not tested."
- "Can I use the printer screen version?" "It is built and tested against stand-ins. Earlier versions ran on a real U1 and showed faults this release fixes, and it needs Root Access. `docs/on-printer.md` says how to try it and how to undo it."
- "Does the colour checker work?" "It is not built yet. The boards passed an arrival test and the firmware runs against stand-in hardware. No accuracy figure exists."
- "Is it safe to leave it running while a print runs?" "Print files run on the printer. Deja Vu1 holds its own writes during an update and holds controls that could harm a running print, each with a reason. Halt, pause and cancel always go through. Watch-only mode lets no write through."

If a person needs a fact that only a real printer or computer can settle, say what you could not check and offer the smallest safe step they can try themselves, with Watch-only mode on first.
