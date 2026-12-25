# What has been tested

Updated 23 December 2026. Deja Vu1 runs on my Snapmaker U1, and every part that works with the printer has run on it except WLED light strips. There are
[photos from that printer](evidence/README.md).

| | Real U1 | Automated, with stand-ins |
|---|---|---|
| Live readings, moving, heating, tool changes, Halt | 22 November 2026, firmware 2.1.2 | Yes |
| Two prints to the end, one of them in two colours | 22 November 2026 | Yes |
| Slicing with Snapmaker Orca 2.4.1, on Windows | 22 November 2026 | Yes |
| The colour checker | 244 readings of 22 spools, 22 December 2026 | Yes |
| The AI: questions, watching the camera, explaining an error | 22 November 2026 and since | Yes |
| The custom UI on the printer's own screen, its looks and its video | To 22 December 2026 | Yes |
| First layer check, black box, printing only the rest | To 22 December 2026 | Yes |
| Home Assistant, go2rtc and Spoolman | With the real services | Yes |
| WLED light strips | No | Yes |

"Automated" means the test suite and checks in a real browser. They use stand-ins, small programs that answer the way Moonraker, Home Assistant and the others do.

## On a real Snapmaker U1

Snapmaker sponsored a U1 for Deja Vu1 through the Innovation Fund, and it arrived on 31 October 2026. It
runs Snapmaker's stock firmware, and Deja Vu1 runs on a Windows computer on the same network.

The live run of 22 November 2026: Snapmaker U1 on firmware 2.1.2 (software
2.1.2.159_20261110113009) with four 0.4 mm heads, all loaded with PLA. Deja Vu1 0.20.37 from the
download install (not a git checkout) on Windows 11, with demo data off (`/api/health` answered
connected true, demo false). A script pressed the buttons in Google Chrome at 1366 × 800 and 390 × 844, from about 13:30 to 17:05. I didn't
only trust the app's screen. A recorder read the printer's own Moonraker readings about four times a second, and the
camera was running, so each result could be checked against both.

- Readings and motion: live readings matched the printer's own. Home all (twice) and Home X, Y
  and Z one at a time, with the 3D twin and the camera side by side: the twin's labels read
  "homing", then "on carriage", while the camera showed the head moving. Four corner moves and the
  centre landed within 0.1 mm of the target. Tool changes T0 to T3 took about 6 s each. Fan, light,
  speed, flow, Z nudge, extrude and retract (10 mm accepted), the G-code console, the bed mesh read
  and motors off worked. The nozzle reached 200 °C in 23 s and the bed 60 °C in 2 minutes 18 s.
- Slicing on Windows: the Slicer's Install engine button installed Snapmaker Orca 2.4.1 (4
  minutes 3 s). It sliced 3DBenchy in 12.7 s and cubes. An unreadable file and a model bigger than
  the U1 were refused with the reason, and the second got a Scale to fit button.
- Two prints that ran to the end: a 20 mm cube, then a two-colour, two-object print (16 mm
  cubes on T0 and T1, 80 layers, 33 minutes estimated), each started through Confirm Print. The
  two-colour print finished 80 of 80 layers (1733 s of printing). The app showed Finished, the
  queue marked the bed as awaiting clearing, the maintenance count rose to 20 prints and Cost
  history recorded 9.6 g and $0.21.
- Print control: Pause (the printer paused 3 s after the click), Resume (13 to 26 s from click
  to printing), speed 80 and 100 (the printer read back 0.8 and 1.0 within 3 s), cancel with its
  two-step button (the printer cancelled within 3 s and the heaters were off about 10 s later), and
  skipping one object during the print (the printer's own list showed it excluded, the app said
  "confirmed by the printer in 1239 ms", and the camera showed that cube wasn't printed).
- Halt and Watch-only: Halt put the printer in shutdown 0.13 s after the click and 0.15 s after
  the second H of H H. Restart firmware brought it back to Ready in 8 to 10 s, twice. Watch-only
  refused 11 kinds of command with a 409 and the reason; the snapshot and the camera still
  answered and the printer did not change.
- Refusals with a reason: extruding more than 100 mm, speed 5 %, Home Z before X and Y ("Must home X
  and Y axes first"), skipping with nothing chosen, and a notification test with no channel set up.
- Camera, files and records: live view and snapshots; a time-lapse of 12 frames played in the
  browser; upload, library and the G-code queue (add, reorder, remove, an STL refused with the reason);
  the Logbook wrote fault entries, including the printer's own pause for a dirty bed and both
  Halts.
- The assistant: with the Claude plan provider it read the printer correctly (about 21 s an
  answer, half a US cent to 2 cents), said so when it lacked data, refused to act in Advice mode and
  waited for approval in Ask mode. One Print watch picture check took 21 s. The saved Gemini
  provider answered "503 high demand" twice. The error guide explained the Halt code as not in
  Snapmaker's table.
- Screens: Alt+1 to 8, G plus a letter, ?, Ctrl+J and H H; three looks in light and dark at 1366
  and 390 px with no sideways scroll; 21 screens in four variants without bad text. Pressing Home
  all twice, and reloading the page in the middle of homing, caused no crash.

One thing didn't work that afternoon. The engine's own arrange and orient steps crash on Windows
(`tools/engine-selftest.py` passed 7 of 9), so the Slicer uses its own arrange.

Since then, on the same U1 (to 22 December 2026): I use Deja Vu1 with this printer, and by now every part that
works with it has run there. WLED light strips are the exception, because I've only checked those with a stand-in. I've also
used Home Assistant, go2rtc and Spoolman with the real services.

- The first layer check, through the printer's camera.
- When a print stops: Print only the rest and the black box.
- The custom UI on the printer's own screen: touch, the looks, picking a look from the computer and
  keeping it on the printer. Play here played Snapmaker's error video on it, with Play, Pause,
  10 seconds back and forward, and Close.
- The colour checker: a Raspberry Pi Pico W and an AS7341 sensor in a printed holder on the printer, with
  the app showing the colour it reads.
- Printer care and controls: calibration, bed mesh care, head care, files on the printer, sending a colour
  to another head, the command check, safe controls, printer announcements and error codes.
- The Slicer's tools, time-lapses, sounds and radio, the terminal, Tester mode and the assistant.

A report from Tester mode on a Windows computer with this U1 came in on 16 December 2026 (version 0.20.64,
six days, 468 presses).

**The printer's own history** has 21 print jobs from 31 October to 5 December 2026. 10 finished (72 hours of
printing, about 1 kg of filament), 10 were cancelled and 1 stopped when the printer's software shut down. 16 of them
used more than one colour, and 8 of those finished.

[Photos from this printer](evidence/README.md).

Earlier, 13 November 2026: adding the printer and connecting to it, live readings, the 3D twin,
Confirm Print, pausing and cancelling, the camera and time-lapses, the Printer page controls and the
AI assistant, which also ran through a paid API key.

## Automated

- The test suite: 4710 tests on Python 3.13 (Linux, 25 December 2026, release 0.23.17 plus the changes after it): 4701 passed
  and 9 were skipped, so none failed. Seven of the skipped ones need MicroPython and the sensor library's source, which weren't on
  that computer. It ran in three parallel parts with `tools/test-chunks.py`.
- Every button (25 December 2026): `tools/button-sweep.js --deep` pressed 9,588 of them in Chromium, with no printer, one, several and one that
  was switched off, at phone width and in the online demo. In Safari on macOS 15, 1,041 presses gave no script error. `tools/fail-check.js`
  presses them while the server refuses, `tools/finder-check.js` chooses all 137 entries of **Find anything**, `tools/printer-gone-check.js`
  switches a printer off and on again, and `tools/steady-check.js` looks for buttons that are redrawn while somebody presses them. `tools/refused-check.js` changes every switch, slider and list while the app refuses each change: every one goes back and says why. All of it ran with stand-in printers.
- Colour checker benchmark (22 December 2026, real sensor, real spools): 22 spools, 244 readings, scored by the app's
  own code (`python3 tools/bench-score.py frontend/benchmark/bench-2026-12-22.json`). With four spools loaded it names one
  right 97.1 % of the time and all four 94.3 % (15 solid spools with a published colour, all 1,365 loads of four; 91.3 %
  and 67.0 % before the changes the readings led to). Limits and the raw counts: [the benchmark](colour-checker-benchmark.md).
- Installing, on GitHub's own computers (24 December 2026, `tools/install-check.py`): the pasted line puts the app on a clean
  computer and opens it, then repairs a copy with a broken file, keeps the saved data, starts from the icon and from the
  double-click file, moves to another port when 8000 is taken, starts the copy that's there without a connection, works for
  an account name like Jürgen 山田, refuses a
  damaged download, and gets its own Python when there is none. It passed on Windows 11 for ARM, Windows Server 2022 and
  2025, macOS 15 (Intel and Apple chip), macOS 26, macOS 27 and Ubuntu 24.04 (PC and ARM). In containers without Python the line also
  set the app up on Debian 12, Fedora, Alpine, Arch and openSUSE. No printer was connected in any of these. The line hasn't been
  tried on Windows 10 or on a Raspberry Pi itself yet.
- A Mac's first day (25 December 2026), on GitHub's Macs with a stand-in printer: the line pasted into Terminal starts Deja Vu1 in
  its own app, macOS asks its one question about the network, **Allow** opens it, setup connects the printer, the app keeps running
  after Terminal quits, and the slicing engine installs and slices a 3DBenchy. Setup and every screen also open in the real Safari
  (`tools/safari-check.py`). No real printer was on the same network as a Mac yet.
- On GitHub: the suite runs on Python 3.8, 3.10, 3.12, 3.13, 3.14 and 3.15 before every release is published.
- Check by check: [the full record](evidence/record.md) lists what each feature's tests cover, with dates.

## Slicing engines

| Engine | Version | System |
|---|---|---|
| Snapmaker Orca | 02.08.01.55 | Linux |
| Snapmaker Orca | 01.10.01.50 (v2.4.1, the release the Slicer installs) | Linux, Windows |
| OrcaSlicer | 2.4.2 | Linux |

Any other build still slices and says "Not tested". What each run made: [engine support](engine-support.md).

## Not built

LED dock rings and spool scales. A WLED strip you already own can show the same states as the rings.
