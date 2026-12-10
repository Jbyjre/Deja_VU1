# What has been tested

Updated 23 November 2026. Three kinds of evidence, kept apart so you can see which is which:

- **Real U1:** run on a real Snapmaker U1.
- **Automated and stand-in:** the test suite (it runs before every release is published), a
  Moonraker stand-in built from Moonraker's source, stand-ins for each outside service built from
  that service's own source, and browser checks in Chromium.
- **In progress:** the hardware still being built, listed at the end.

## On a real Snapmaker U1

Snapmaker sponsored a U1 for Deja Vu1 through the Innovation Fund (delivered 31 October 2026). It
runs Snapmaker's stock firmware, and Deja Vu1 runs on a Windows computer on the same network.

**The live run of 22 November 2026.** Snapmaker U1 on firmware 2.1.2 (software
2.1.2.159_20261110113009) with four 0.4 mm heads, all loaded with PLA. Deja Vu1 0.20.37 from the
download install (not a git checkout) on Windows 11, with demo data off (`/api/health` answered
connected true, demo false). A script drove Google Chrome at 1366 × 800 and 390 × 844. Each result
was checked against two witnesses besides the app's screen: the printer's own Moonraker readings,
polled about four times a second by a recorder, and the camera. It ran from about 13:30 to 17:05.

- **Readings and motion.** Live readings matched the printer's own. Home all (twice) and Home X, Y
  and Z one at a time, with the 3D twin and the camera side by side: the twin's labels read
  "homing", then "on carriage", while the camera showed the head moving. Four corner moves and the
  centre landed within 0.1 mm of the target. Tool changes T0 to T3 took about 6 s each. Fan, light,
  speed, flow, Z nudge, extrude and retract (10 mm accepted), the G-code console, the bed mesh read
  and motors off worked. The nozzle reached 200 °C in 23 s and the bed 60 °C in 2 minutes 18 s.
- **Slicing on Windows.** The Slicer's Install engine button installed Snapmaker Orca 2.4.1 (4
  minutes 3 s). It sliced 3DBenchy in 12.7 s and cubes. An unreadable file and a model bigger than
  the U1 were refused in words, with a Scale to fit button for the second.
- **Two prints that ran to the end.** A 20 mm cube, then a two-colour, two-object print (16 mm
  cubes on T0 and T1, 80 layers, 33 minutes estimated), each started through Confirm Print. The
  two-colour print finished 80 of 80 layers (1733 s of printing). The app showed Finished, the
  queue marked the bed as awaiting clearing, the maintenance count rose to 20 prints and Cost
  history recorded 9.6 g and $0.21.
- **Print control.** Pause (the printer paused 3 s after the click), Resume (13 to 26 s from click
  to printing), speed 80 and 100 (the printer read back 0.8 and 1.0 within 3 s), cancel with its
  two-step button (the printer cancelled within 3 s and the heaters were off about 10 s later), and
  skipping one object during the print (the printer's own list showed it excluded, the app said
  "confirmed by the printer in 1239 ms", and the camera showed that cube was never printed).
- **Halt and Watch-only.** Halt put the printer in shutdown 0.13 s after the click and 0.15 s after
  the second H of H H. Restart firmware brought it back to Ready in 8 to 10 s, twice. Watch-only
  refused 11 kinds of command with a 409 and the reason in words; the snapshot and the camera still
  answered and the printer did not change.
- **Refusals in words.** Extruding more than 100 mm, speed 5 %, Home Z before X and Y ("Must home X
  and Y axes first"), skipping with nothing chosen, and a notification test with no channel set up.
- **Camera, files and records.** Live view and snapshots; a time-lapse of 12 frames played in the
  browser; upload, library and the G-code queue (add, reorder, remove, an STL refused in words); the
  Logbook wrote fault entries by itself, including the printer's own pause for a dirty bed and both
  Halts.
- **The assistant.** With the Claude plan provider it read the printer correctly (about 21 s an
  answer, half a US cent to 2 cents), said so when it lacked data, refused to act in Advice mode and
  waited for approval in Ask mode. One Print watch picture check took 21 s. The saved Gemini
  provider answered "503 high demand" twice. The error guide explained the Halt code as not in
  Snapmaker's table.
- **Screens.** Alt+1 to 8, G plus a letter, ?, Ctrl+J and H H; three looks in light and dark at 1366
  and 390 px with no sideways scroll; 21 screens in four variants without bad text. Pressing Home
  all twice, and reloading the page in the middle of homing, caused no crash.

**Not verified on a real U1:** a link that drops during a move, two browser tabs at once, a real
notification send (no channel was set up), Backup restore (the read said more than 10,000 data
files need an offline backup), installing an app update, the Colour, Farm, Sandbox, plugins and
Compare screens beyond opening them, the Away from home card beyond opening it (Tailscale was not
installed on that computer), playing one of the printer's own time-lapse videos, how much plastic a
10 mm extrude moved, Print watch running by itself over a whole print, and the Windows launcher,
start at sign-in and recovery paths. The engine's own arrange and orient steps crash on Windows
(`tools/engine-selftest.py` passed 7 of 9); the Slicer uses its own arrange.

**Earlier, 13 November 2026:** adding the printer and connecting to it, live readings, the 3D twin,
Confirm Print, pausing and cancelling, the camera and time-lapses, the Printer page controls and the
AI assistant, which also ran through a paid API key.

## Automated and stand-in

- **The test suite:** 2751 tests passed on Python 3.13.18 (Linux, 10 December 2026, version 0.20.61 plus Files, On the printer). They ran as 183 modules of one test file each, one after another in foreground chunks of at most nine minutes, by a script that remembers each result (about 2,704 seconds, 45 minutes of test time); seven tests were skipped, two that need MicroPython and five that need the sensor library's source, neither of which is installed on this computer. Two modules failed in the first pass and the quoted test count failed as expected: the colour checker setup window's browser check failed once on the packet-time line and passed on a second run of its own module (it is flaky on this computer, as before), the Projects browser check failed because the new card's List and Grid buttons shared a `data-view` attribute with its own Grid button (the new card has its own attribute now; the module passed afterwards), and the documents still said 2717 (updated). 34 tests are new: 29 in `tests/test_printer_files.py`, one in `tests/test_printer_extras.py` and 4 in `tests/test_printer_files_browser.py` (70 browser checks in `tools/printer-files-check.js`). Nothing ran on a real U1, a real engine, a second device, Windows or macOS. The run before it: 2717 tests passed on Python 3.13.18 (Linux, 10 December 2026, version 0.20.60 plus the Slicer's calibration prints and print order). They ran as 181 modules of one test file each, one after another in foreground chunks of at most nine minutes, by a script that remembers each result (about 2,670 seconds, 44 minutes of test time); seven tests were skipped, two that need MicroPython and five that need the sensor library's source, neither of which is installed on this computer. Three modules failed in that first pass and each was dealt with: the check that no web address in the backend is missing from the privacy list found the Klipper documentation address that `backend/calibration.py` carried and the page never used (removed; the module passed afterwards), the check that the quoted test count is the same everywhere failed because the documents still said 2671 (updated), and the connection orb's browser check failed once on a phone-width colour read that came back blank and passed on a second run of its own module (3 of 3; the cause was not found). The two Slicer saved-set browser checks and the colour checker setup window's browser check did not fail this time. 46 tests are new: 39 in `tests/test_calibration.py`, 2 in `tests/test_slicer_working.py` and 5 in the new browser and Node test files for calibration and print order. Nothing ran on a real U1, a real engine, a second device, Windows or macOS. The run before it: 2671 tests passed on Python 3.13.18 (Linux, 10 December 2026, version 0.20.59 plus the touch cards on the 3D twin, its quiet line, the layer slider, supports and the prime tower in the preview, the printers wall and the pre-push check). They ran as 177 groups of one test file each, one after another (2,860 seconds, about 48 minutes of test time), because two serial runs were cut short when the cloud computer restarted; the groups were run by a script that remembers each result, so a restart cost one file. Two Slicer browser tests failed in the groups on one step, saving a named set of settings (the page waited 30 seconds for the set to appear), as they did on 1 and 2 December; they passed in a second run of their own file (the cause was still not found). A test that pins the order of the page's last stylesheets failed in the first, cut-short run because the page gained two stylesheets; it and the same check in the frame walk's test list both now and pass. The test count quoted in the documents was out of date, and the check that it is the same everywhere failed on all four of GitHub's Python jobs until it was updated; those jobs ran the whole suite with 58 browser tests skipped (they have Node but not Playwright) and passed on Python 3.8, 3.10, 3.12 and 3.13 afterwards. The G-code console's browser check failed once in the first, cut-short run and passed on its own (82 of 82 checks) and in the groups (the cause was not found). Seven tests were skipped in the groups, two that need MicroPython and five that need the sensor library's source, neither of which is installed on this computer. The suite has 106 more tests and 7 more test files than the run before it. The run before it: 2565 tests passed on Python 3.13.18 (Linux, 2 December 2026, version 0.20.57 plus the printer-side Security checks, Forget all keys, the connection orb and the G-code console). 2,553 of them ran in 23 groups of test files one after another before the console work (2,527 seconds, about 42 minutes of test time) and then the modules that failed ran again; the 12 tests added with the console ran on their own and passed, and so did the modules the console work touched (the printer control, plugin, security, source-reading, online demo and text audit tests, and the API tests), which ran again after it. Three existing tests that sent a move to a printer that is mid-print were changed to send a command that is not a move, because the console now refuses moves then. Two tests failed in the groups and each was dealt with: the check that no server sentence is built from English words found one (the heater tuning message named the bed or the nozzle inside one sentence; it is two whole sentences now), and the check on the order of the last scripts found the orb's script between the Activity tray and the sidebar (it loads after the Halt script now). Two Slicer browser tests failed once on one step, saving a named set of settings, as they did on 1 December; they passed on a second run and the same 104 checks passed 104 of 104 run alone (the cause was still not found). The test count quoted in the documents was out of date until it was updated, and that check failed until then. The colour checker setup window's browser check did not fail this time, and it is still not fixed. The run before it: 2492 tests passed on Python 3.13.18 (Linux, 1 December 2026, version 0.20.56 plus Settings, Security and the page policy). They ran in 12 groups of test files one after another (2,666 seconds, about 44 minutes of test time) and then the modules that failed ran again. Nine tests failed in the groups and each was dealt with: the check that the quoted test count is the same everywhere failed (the documents still said 2424; fixed); the shell test and the frame walk expected Settings to list nine groups and it lists ten, with Security (both updated); the version history's phone tour pointed at the old device lock checkbox, which Security replaced (it points at the phone button now); the browser walk failed because its own control, which plants an image with an inline handler to prove the walk can see an injection, is now refused by the page policy and the browser says so in the console (the walk expects that refusal and checks that it happened); two Slicer browser tests failed on one step, saving a named set of settings, which waited 30 seconds for the set to appear (the cause was not found; the same 104 checks passed 104 of 104 run alone and again in the second pass); one Moonraker client test, which waits for a dropped connection to be noticed by a stand-in printer, failed once (it passed in the second pass, and nothing it uses was changed); and the colour checker setup window's browser check failed, which is the flaky check that is still open (see below). The second pass ran those 11 modules again, 202 tests, and everything passed except that check; it then passed in two more runs of its own module. Seven tests were skipped in the first group that holds them, two that need MicroPython and five that need the sensor library's source, neither of which is installed on this computer. 68 tests are new in this run: 64 in `tests/test_security.py`, 2 in `tests/test_security_browser.py` and 2 in `tests/test_security_card_browser.py`. The run before it: 2424 tests passed on Python 3.13.18 (Linux, 29 November 2026, version 0.20.54 plus the Projects part of Files and the privacy list). 2412 of them ran in 12 groups of test files one after another (about 40 minutes of test time) and then re-runs of what failed in it. What failed in the groups and what was done: the check that the quoted test count is the same everywhere failed (the documents still said 2365; fixed, that module run again); two of the Slicer's 104 browser checks failed because they opened Files and clicked a library card, which now lives under Library (the check opens `#/library` now, 104 of 104 passed afterwards); one of the frame walk's 94 browser checks failed once and passed in three direct runs; one API test timed out at its 15 second limit while adding the sample files, which takes 16.7 seconds on this computer with or without these changes (the limit is 60 seconds now, 4 of 4 passed afterwards); and the colour checker setup window's browser check failed. That check is flaky here and still open: it passed in one of three runs of its module on this version and failed in both runs on the unchanged 0.20.54, each time on a different check, so this change did not cause it. Seven tests were skipped in two groups, two that need MicroPython and five that need the sensor library's source, neither of which is installed on this computer (both ran on 27 November). 47 tests are new in that run: 36 on the Projects list and Open, 10 on its routes and 1 that runs the browser check. The 12 tests added afterwards (11 that check the privacy list against the code and 1 that runs its browser check) ran afterwards, together with the modules that read the page or Settings (the quoted numbers, the online demo, the data-folder check, the explainers, the command bar, the sidebar, the page's scripts, the version history, the translation catalogue and its browser walk, the frame walk, the text audit and the API tests: 222 tests, all passed). The run before it: 2352 tests passed on Python 3.13.18 (Linux, 27 November 2026, version 0.20.51 plus the colour checker setup entry points), after one serial run of 2,201.0 seconds (37 minutes) of test time. That run had one failure, the check that the quoted test count is the same everywhere (the documents still said 2350), fixed afterwards and that module run again, and five skipped tests, the check of the firmware's calls against the sensor library's source, which needs the library's file and was run on its own on the same day against the real source (5 passed). Two tests are new: the four places that offer the colour checker's setup, opened in a browser with the module off. The run before it: 2350 tests passed on Python 3.13.18 (Linux, 27 November 2026, version 0.20.49 plus the colour checker hardening), after one serial run of 2,207.1 seconds (37 minutes) of test time. That run had one failure, the check that the quoted test count is the same everywhere (the documents still said 2328), fixed afterwards and that module run again, and five skipped tests, the check of the firmware's calls against the sensor library's source, which needs the library's file and was run on its own against the real source (5 passed). 22 tests are new: the firmware's survival and odd replies (9), a stand-in Pico at this computer's network address with the device lock off and on (6), the firmware under MicroPython (2) and the sensor library check (5). The run before it: 2328 tests passed on Python 3.13.18 (Linux, 25 November 2026, version 0.20.48 plus the colour checker release), after one serial run of 2,344.6 seconds (39 minutes) of test time, with no failures and no test skipped. The run before it, on the same code before three fixes: 2326 tests, 2,345.8 seconds, two failures (the quoted test count and the rule against building a sentence from words, in the colour report), both fixed. The run before it: 2203 tests passed on Python 3.13.18 (Linux, 25 November 2026, version 0.20.46 plus the release that translates the version history), after one serial run of 2,342.6 seconds (39 minutes) of test time, with no failures and one test skipped. The run before it: 2203 tests passed on Python 3.13.18 (Linux, 25 November 2026, version 0.20.44 plus the release that says how well each head fits a colour), after one serial run of 2,303.5 seconds (38 minutes) of test time, in which the only failures were this count and one timing test that passed again alone. The run before it: 2199 tests passed on Python 3.13.18 (Linux, 25 November 2026, version 0.20.43 plus the release that adds search and sort to Files), after one serial run of 2,321.7 seconds (39 minutes) of test time, in which the only failure was this count.
  The run before it: 2030 tests passed on Python 3.13.18 (Linux, 23 November 2026, version 0.20.38 plus the live-run fixes), one serial run, 1,760.3 seconds (29 minutes) of test time in all; the one test that failed in that run, the tester walk's check of the first run, expected seven setup steps and setup now has an eighth, the Language step, so the walk and the test were updated and that module (8 tests) passed on a rerun. The first full run of this version (1,787 seconds) had three failures, all real: the explain button's click handler swallowed every click for 700 ms after it opened the error window (two error-window checks), and the 409 for a refused command also answered a read that a stand-in printer does not support, which the browser walk reported as a console error; both were fixed (a read stays 502) and each module passed on a rerun. The run before it: 1993 tests (22 November 2026, version 0.20.37 plus the translation setup), one serial run, 1950 seconds (32 minutes 30 seconds); the test that checks the quoted test count failed on the first pass (this page still said 1951) and passed once the count was updated. The run before it, the same day: 1951 tests (version 0.20.36 plus the fixes for 3MF projects that the slicing engine refused), five serial parts of 265, 426, 337, 460 and 463 tests (1719 seconds in all, 28 minutes 39 seconds), after one fix of the same kind (it still said 1922). The run before that, the same day: 1922 tests (version 0.20.34 plus the Slicer's camera, keys, filament picker and saved settings), one serial run, 1600.9 seconds (26 minutes 41 seconds), after one fix: the test that checks the quoted test count failed first (it still said 1911) and passed once the count was updated; the other 1921 passed the first time. The run before it, the same night: 1911 tests, 1672.9 seconds, no failures. The run before that, also the same night: 1911 tests, 1781.1 seconds; six failed (the stylesheet-order test, the browser walk's old set-up card and model panel, a settings-file test that replaced the path where it was not read, a message-text test, a tester code pointer to a removed file, and the Slicer's reload check once under load); each passed after its fix. The run before that: 1882 tests (21 November 2026, version 0.20.32 plus error codes), 1685.7 seconds (28 minutes 6 seconds), no failures. The run before that: 1877 tests (the same day, before the reconnect reading and the window's browser check were added), 1725.9 seconds; one test failed in that run, the quoted test count, and passed once the count was updated. The run before that: 1806 tests (version 0.20.30 plus the spacing and padding fixes and the stronger text audit), 1545.0 seconds, no failures. The run before that: 1805 tests (the same day, before the last two spacing fixes), 1551.7 seconds, no failures. The run before that: 1803 tests (Linux, 21 November 2026, version 0.20.29 plus the Printer room, the glass and text systems and the Overview rebuild), 1553.1 seconds; one test failed in that run, the quoted test count (1789 until that change added 14 tests), and passed once the count was updated. The run before that: 1789 tests (Linux, 20 November 2026, version 0.20.27 plus the Printer screen, Overview and frame rebuild), one serial run, 1275.4 seconds (21 minutes 15 seconds); three tests failed in that run and passed when run again after their fixes: the quoted test count (1762 until this change added 27 tests), the setup walk (the opening scene read the browser's storage directly, which broke start-up where a browser blocks it) and the frame test (it looked for a phrase from the old layout). The run before it: 1762 tests (Linux, 20 November 2026, version 0.20.25 plus the SHELL frame), one serial run, 1379.0 seconds (22 minutes 59 seconds), no failures. The run before it, on slightly earlier code, ran the same 1762 tests with two failures, both in tests written for the frame (one expected a label that the accessibility fix had removed, one read the strip's printers by that label); both were corrected. The run before that: 1729 tests (Linux, 20 November 2026, version 0.20.24 plus the fixes for three tests that failed now and then on GitHub), one serial run, 1290.8 seconds (21 minutes 31 seconds); its one failure was the check that the quoted count is right (it still said 1727), which passed once the number was updated. The run before that: 1727 tests (Linux, 20 November 2026, version 0.20.22 plus the tester fix and its replay test), one serial run, 1308.9 seconds (21 minutes 49 seconds); the run had one error, in the test of the failed-slice report, which read Tester mode's event a few milliseconds before the slicing thread wrote it (the job reads "failed" slightly earlier); the test now waits for the event, and the slicer bridge, slice diagnosis and count-check tests (104) passed when run again on their own (39.7 seconds), the count check among them. The run before that: 1726 tests (Linux, 19 November 2026, version 0.20.22 plus the tester fix), one serial run, 1305.4 seconds (21 minutes 46 seconds); the check that the quoted count is right failed on that run (it still said 1692) and passed once the number was updated. The run before that: 1692 tests (Linux, 18 November 2026, version 0.20.18 plus the page bar), run in four serial parts of 509, 407, 343 and 433 tests (1018 seconds in all); the check that the quoted count is right failed on the first pass (it still said 1681) and passed once the number was updated. The run before that: 1681 tests (Linux, 18 November 2026, version 0.20.17 plus the 3D twin following homing), one serial run, 1062.8 seconds; the same check failed on that run (it still said 1674) and passed once the number was updated. The run before that: 1674 tests (Linux, 18 November 2026, version 0.20.15 plus the first-run
  fixes and the always-on Tester mode with its test round and questions, together), run in two waves of parallel
  groups: four groups of tests that need no browser (1601 tests, 270 seconds from start to finish), then four groups
  of browser-driven tests (73 tests, 134 seconds). Together that is 960.2 seconds of test time. The browser walk
  failed once in the second wave, when a 45-second wait ran out while three other browser groups shared the four
  processor cores, and passed when run again on its own (82.1 seconds); the total counts that passing run. The run
  before it, on the Tester mode branch alone: 1665 tests (17 November 2026), in three parts of the test files: 275.4,
  420.6 and 382.7 seconds of test time (1078.7 seconds in all). The run before that, on the first-run fixes branch
  alone: 1621 tests (17 November 2026), five parallel groups: 1278.8 seconds of test time in all, 516 seconds from
  start to finish; the check that the count quoted here is right failed on that run (it still said 1612) and passed
  once the number was updated. The run before that: 1612 tests (17 November 2026, version 0.20.15 plus Tester mode and
  its checks), one serial run: 1369.6 seconds (22 minutes 50 seconds). The run before that: 1557
  tests (16 November 2026, version 0.20.14 plus colour calibration, the sensor in Confirm Print, the browser
  walk and the screen fixes it found), run as five parallel groups (the browser walk on its own): 977.9 seconds of test time in all, about 254
  seconds from start to finish. The browser walk's group failed once on a wait that was too short while the
  other groups loaded the computer; its waits were lengthened and it passed again, also under artificial load.
  The run before it: 1513 tests, 868.0 seconds of test time in all and 373 seconds from start to finish
  (16 November, before these changes); the single run before that: 1510 tests in 1126.4 seconds
  (13 November). GitHub Actions runs the suite on Python 3.8, 3.10, 3.12 and 3.13, and the release job
  runs it again before publishing. A test (`tests/test_public_numbers.py`) fails when the test count in the
  README, this page, the board or the slicer record, or a figure in the board's picture, no longer matches
  the code.
- **Security (1 December 2026, Linux, nothing on Windows, macOS, a real printer or a real second device):** `tests/test_security.py` runs against the real server with a `Host` label standing in for another device: the three access choices and who may change them, the paired device list and its last-seen times, the list of what other devices did, the port closing for "only this computer", headers on every page and the hashes of the two inline scripts, refused requests (another site, a rebound name, a forwarding header), hostile and reserved file names, oversized and garbled bodies, a flood of connections, a zip and an XML bomb, planted tokens that appear in no answer and no backup, backups that leave out device keys and drop them from older backups, a plugin pane's own policy, and the page's files holding no inline handler or `eval`. `node tools/csp-check.js` opens 20 places and every part of every screen in Chromium at 1366 and 390 px with the policy enforced: no blocked script, the live link opens, a plugin pane runs, an inline script and an inline handler written into the page are both refused. `node tools/security-check.js` drives the Security card in light, dark and phone width (105 checks, with a real mouse press that must not move the screen). `python3 tools/security-audit.py` asks 116 GET routes twice in an empty data folder and the second round changes no file. A Bandit 1.9.4 scan of `backend/` (`-ll`) reports nothing at medium or high severity after two fixes and twelve documented exceptions; its 91 low findings were counted, not reviewed. `docs/security.md` has the findings and what was not built.
- **Projects from other slicers (29 November 2026):** `tests/test_project_index.py`, `tests/test_project_index_api.py` and `tests/test_projects_browser.py` run the Projects list, the permission to read the slicers' folders, Open and the conversion of the sample project from each source (a MakerWorld project with three plates, an Elegoo project, a five-colour project, a PrusaSlicer project, and a project already set up for Snapmaker), the earlier copy kept when a project changes, and the hand-off to a slicer with a stand-in program starter. The browser check runs at 1366 and 390 px in light and dark against a stand-in slicer folder. The time and weight of a sliced project are read the way OrcaSlicer's own 3MF writer and reader define them (its source was read; no project that a slicer sliced was opened). Not run: a real install of each slicer, the real Windows and macOS program starters, and a converted project opened in Snapmaker Orca itself.
- **Files search and sort** (25 November 2026, Chromium on Linux). At 1366 and 390 px with the 12 sample files and a
  1.3 mm STL: a search with no match said so in words, sorting by name and by longest print reordered the cards, the
  sort was the same after a reload, the 1.3 mm STL was the only card tagged May be in inches and its panel named Scale
  × 25.4, the three-plate sample said 3 plates, no sideways scroll and no page error. `tests/test_model_inbox.py`
  checks the plate count and the page parts.
- **Models** (25 November 2026, Chromium on Linux). In the browser at 1366 and 390 px wide, typing a search changed each site's tile to that site's search, starring Cults added it to the search, and Search opened a new tab. With Watch my Downloads on, an STL written into the watched folder became an offer on the Models page 1.9 seconds later, and on the Files screen at the bottom of the window, where Keep in Files added it; no browser errors and no sideways scroll. 17 tests cover new files only, the folder left as it was, names outside the folder refused, a zip with junk and a path that climbs out of it, a 3MF's designer, title and licence, the page Linux records with a download, private addresses refused before and after a redirect, a web page or a file over 64 MB refused, redirect loops, and the route. Not checked: a real model site's download, the page Windows records with a download, and macOS.
- **Plugins** (25 November 2026, Chromium on Linux, the stand-in printers). The example plugin in `docs/plugins/house-rules` was added through the Plugins card's route, granted one of its two permissions and switched on; its pane opened at 1366 and 390 px wide and showed Demo printer 1's heads through the practice printer, while the pane itself could read neither the page around it nor its cookies (both refused with a security error), and the browser reported no errors. In a first try the test browser's own service-worker blocker made the pane throw an error; the pane was closed and its plugin switched off, with the reason on its card, as designed. 22 tests cover the rules a plugin must follow, permissions granted and refused through the routes, the practice printer, safe start (the built-in Print cost included), the Confirm Print checks, a plugin action in an automation and the slicer hand-off script. Not checked: a plugin against a real U1, and the hand-off script from inside a slicer.
- **Translations** (22 November 2026, Chromium on Linux, demo data, the pseudo language and a two-text German stand-in served in place of a file; before any real language existed). `tests/test_i18n.py` (38 tests, also on Python 3.8) covers the scanner (what counts as a word on screen, sentences with pieces, HTML text and attributes, icons stuck to labels, the server's sentences), the catalogue files, the checks on a translation and the commands in a temporary folder. `tests/test_i18n_browser.py` runs `node tools/i18n-check.js`: 25 loader scenarios (English fetches nothing, text added later and changed in place, pieces moved by a pattern, code and `translate="no"` left alone, attributes and dialogs, a missing language file, the picker and the saved choice), then all 19 screens and every part of them in English and in pseudo with no script error and the same cards, headings, help buttons and part buttons (with the old English-only lookup put back, 17 screens differed). `node tools/text-audit.js --lang pseudo` ran on 270 screens (1366, 1024 and 390 px, light and dark, very long names): one run reported 10 findings on the 3D printer sheet at 1024 px while four other browser runs used the computer, and the same screens alone found nothing. 67 percent of the visible words on those screens were reached by the catalogue. The online demo on a static host loaded in English and pseudo with no script error. Not tested: a real translation, a native speaker's reading, a phone, searching the command bar in another language, a real printer.
- **Spanish** (23 November 2026, Chromium on Linux, demo data). Written by an AI in one session; no native speaker has read it. `tests/test_i18n.py` is 43 tests now, five of them new: every English text has a Spanish one and none is left over, the picker offers it by its own name, the six screen names read the same everywhere, no answer repeats or drops a piece of a sentence, and no server sentence is glued together from bare English words (`TestSentencesStayWhole`). `python3 tools/i18n.py check`: 6,278 good, 0 refused, 0 stale. `node tools/i18n-check.js` with Spanish installed: 19 screens and every part, 0 script errors, 0 screens built differently; of 2,426 distinct visible texts, 424 are not in the list (300 are release notes). `node tools/text-audit.js --lang es --widths 1366,390`: 90 screens, 0 findings after one fix. `node tools/setup-walk.js`: 30 checks, 11 of them on the new Language step. Found by this work and fixed: choosing a language did not reload the page (every address ends in `#/place`), and sixteen sentences were built from a bare English word. Not tested: a native speaker's reading, a phone, the command bar's search in Spanish, a real printer with the app in Spanish.
- **Calibration prints and print order in the Slicer** (10 December 2026, Node and Chromium on Linux, the stand-in engine and demo printer, software graphics; **no real engine, no real printer, no printed tower**). `tests/test_calibration.py` is 39 tests on `backend/calibration.py` (the five tests' numbers and bands, Klipper's tuning command for each, the printer-command check, the result worked out from a reading, the tower meshes closed and outward-facing, the command written before the first layer, the slice job through the stand-in engine, the routes) and on the printer-setting allowlist, including the three clearance numbers. `tests/slicer_sequence_check.js` is 16 checks on the geometry of printing one object at a time (outlines, the gap between outlines, the engine's two rules, a moved object's outline reused, 200 objects in under a second). `node tools/calibration-check.js` is 20 checks in Chromium (the card, the printer's command list deciding a line, the tower on the plate, a second model refused, a slice whose file carries the tuning command before the first layer, the person's own settings left alone, the result and Keep it, Stop, 390 px) and `node tools/order-check.js` is 31 (the switch, missing and typed numbers reaching the engine as printer settings, objects too close or too tall named on the card and in the problem list, the buttons and Tallest last, the plate saved for a slice listing the objects in the set order and only while the switch is on, 390 px). `node tools/slicer-check.js` still passes its 104 checks. **Not verified:** that Snapmaker Orca's own by-object check accepts or refuses the same plates (its rules were read from its source, not run); that a typed clearance reaches the engine's check as intended; the tower sizes and the printer commands on a real U1; and whether the printed towers show what the card's help text says.
- **Cutting in the Slicer** (25 November 2026, Node and Chromium on Linux, the stand-in engine, software graphics). `tests/slicer_cut_check.js` makes 23 checks on the geometry alone: a flat and an upright cut through a box, an L-shaped block (a corner that bends inward), a box with a hollow inside (a hole in the cut face), two separate blocks, a sphere cut at any angle, a donut (a ring, and two discs) and a twelve-pointed star; every part is a closed solid (each edge shared by exactly two triangles, one each way) and the two parts' volumes add up to the model's, over 1,800 random cuts of a sphere, a donut and a star block. The first run of the random cuts found one fault, a cut face whose last three corners lay on a line lost its triangle of no area and left a gap; fixed. A 489,000-triangle model cut in 0.19 s. `tests/slicer_model_check.js` is 35 checks, 11 of them new: cutting and splitting make edited parts that name no file until they are saved, a part is sized, stood on the plate and keeps the volume, one undo restores the model, a mirrored and turned model cuts closed, a tilted part placed cut face down stands on a flat face as large as the cut, the 32-object limit, and painted colours dropped and said so. `node tools/slicer-check.js` is 104 checks, 16 of them new: the Cut tool opens from the button and the C key, the plane and the parts' thickness follow the height, a missed plane switches Cut off, the parts have the right sizes and volume, undo and redo, the STL the server holds for each part has the cut shape's volume, slicing the cut plate sends the two cut files and not the model they came from, the parts come back after a reload, Enter in the height box cuts once, and Escape leaves the tool; the panel was looked at in light, dark and at 390 px. Before this work, Split into parts sent every piece to the engine as the whole original model. Not tested: a cut plate on the real engine (the engine's download was refused in the sandbox) and on a real U1, a model larger than about 500,000 triangles, and a phone.
- **The browser walk** (`node tools/browser-walk.js --axe`, 16 November 2026, Chromium on Linux): all 17
  places at 1366 px and 390 px, in light and dark, with demo data and with none (136 visits), plus 17
  workflow runs: importing a file, Confirm Print on every sample G-code file, a slow answer for an earlier
  file, the queue, opening a model, the slicer set-up card, phone pairing, the colour sensor on a stand-in
  printer, and script payloads planted in file names, printer names, spools and notes. No script error, server
  error, sideways scrolling or stray `undefined` text, and no payload ran. It took 5 minutes 20 seconds. Each
  check was shown to fail on a planted fault first. [Check Deja Vu1 yourself](for-reviewers.md).
- **The frame and the Printer room** (21 November 2026, Chromium on Linux, demo data, software graphics). `node tools/pagebar-walk.js` makes 93 checks: nothing across the top or the bottom of the page, the eight places and their parts, Practice printers left out of the toolbar until Settings switches them on (and a link to them opening All printers while they are off), 14 old links landing on the new home, the sidebar resting as icons in three places and opening over the page without moving it, still open while the pointer is just beside it or comes back within the grace period, closed about a second after the pointer goes far away, closed at once by a press outside and opened by a flick to the window edge, the floating dock with the orb and no printers or Find in it, a printer picked from the sidebar, Halt on the Printer screen and on none of seven other places (one press, the two-press setting, H H and Restart firmware, each said in words), the command bar with its shortcuts, the 3D scene filling the window behind everything with no rails or dividers, the print card top left, the camera top right and the tool palette down the left, the heads, the bed and the chamber carrying their temperature on the machine, the camera window taking the picture's own shape and showing all of it, Overview showing no 3D printer, a Move sheet that brings the 3D printer and the camera beside the pad and hands them back on Escape, cards over the room that do not scroll, Settings' groups and search, Maintenance's rows and its filter band, Files' drop zone, no explainer lines for "I know my way around", eight places at 390 px with no sideways scrolling and Halt only on the Printer screen, and the Workbench, Control room and Glass looks (`tests/test_pagebar.py` runs it where Chromium is installed). The same build passed the first-run walk (`node tools/tester-walk.js`, 40 checks), the set-up walk (`node tools/setup-walk.js`, 19 checks) and the page-bug checks (`node tools/testfix-check.js`, 62 checks, including no freeze over 200 ms in ten idle seconds on the Printer screen).
- **Text that does not fit** (21 November 2026, Chromium on Linux, demo data with every printer, file and task name made about 70 characters longer, software graphics). `node tools/text-audit.js --widths 1366,1024,768,600,390 --dark --focus` opens every screen, sheet and Settings group in light and dark, 450 screens in all, and reports text that is cut with no way to read it, outside its panel, a control that a box cuts away or pushes out of the window, over other text, broken down to one character a line, touching the edge of its panel, wrapped where a label must not wrap, under 11 px, on a control under 24 px or without a name, panels that touch, overlap or are not 14 px apart, and any Tab stop with no visible focus. Its first run, at 1366 and 390 px, found 1033 problems. A later round of checks (hidden controls, stacked text, text flush with its panel, panel gaps), each shown to fail on a planted fault first, found stacked cards with no gap on five screens, printer cards without padding, a button pushed out of a Settings card and a time label broken to one character a line, all fixed; the last run, 450 screens in light and dark, found none, and the keyboard pass at 1366 and 390 px (90 screens) found none. The audit is part of `tests/test_text_system.py` at 1366 and 390 px. Not tested: very long names in a language other than English, and right-to-left text.
- **Accessibility after the Printer room** (axe-core 4.14.1, WCAG 2.0 to 2.2 A and AA plus best practices, `node tools/browser-walk.js --axe`, 21 November 2026): 21 places, 168 visits and 17 workflow runs, no problems, and again with the same result after the spacing and padding fixes. An automated check covers part of WCAG; it does not replace a screen-reader test.
- **The opening scene** (21 November 2026, software graphics, `?intro=force` because this browser skips it by design): at 1366 and 390 px it holds the close-up, pulls back, hands the 3D printer back to the Printer screen and leaves no class or layer behind, with no script error. Not tested: how it looks and feels on a real graphics card.
- **Tester mode** (19 November 2026, Chromium on Linux, against a stand-in printer, not a real U1). The tests
  cover the always-on build (no switch on screen, the server refuses to switch it off, `DEJAVU_TESTER=0` keeps a run out of the
  record and every `/api/tester` route answers 403), the 22 questions (nine sections, every one skippable, a one-press "Didn't try
  it" on the two phone and AI questions, answers saved as typed, answers from the earlier 52-question build moved aside, and the
  wording compared with the list sent to testers where that file sits next to the repository), the masking of addresses, keys,
  folders with a user name and the names of files, printers and spools through every way in (answers included), a synthetic week
  of 26 MB thinned to a zip under 25 MB with the totals unchanged, the five files of the saved zip, how presses were made, the
  paths between screens, the first run, errors named by kind and tied to a part of the app, and the "Fix first" list: requests
  that waited at the same moment as one item with what the server was doing, requests that failed because the page lost the
  server as one item, the app's own faults apart from conditions around it, a failed slice's whole engine output, no more than
  ten items, and nothing private in any file. Watch-only mode with Tester mode on, and `tools/tester-reports.py` combining
  reports of schemas 1 to 3, are covered too. `node tools/tester-walk.js` (40 checks) starts one server with `DEJAVU_TESTER=0`
  (the browser sends nothing) and then the shipped build: the first-run setup with no tester pop-up, the note button in the floating dock in the corner and away from the middle of the page, every place, a double and a
  right press, a list choice, shortcuts, the quick tour, a print on the stand-in printer, a request held back 2.6 seconds, a
  button that freezes the page for 1.4 seconds, an error, a failed promise, an error toast, a tagged note written right after the
  error, the 22 questions opened from Settings with 7 answered, and the zip saved from Settings. A phone-sized touch browser taps
  something and the record says touch. It opens the zip's `report.html` with no network at 1366 px and 390 px in light and dark.
  axe-core 4.10.2 (WCAG 2.2 AA and best-practice rules) finds nothing on the Settings card, the questions (the first section and
  the Phone and AI quick answers) or the note panel, at 1366 px and 390 px in light and dark (20 November). An automated scan covers part
  of WCAG and does not replace a screen-reader test. Not repeated for this build: the measurement of what recording costs on the
  Printer page (17 November, earlier build: press to next paint -1.1 %, main-thread time +3.7 %, mean frame time +9 % from a few
  slow frames, median equal at 16.7 ms). Not tested: Tester mode on a real U1, on Windows or macOS, or in a browser other than
  Chromium.
- **Page and server fixes from a tester's report** (19 November 2026, Chromium on Linux with software graphics, against the
  stand-in printer in `tests/fake_moonraker.py`, not a real U1). `node tools/testfix-check.js` runs nine scenarios and 62 checks;
  `tests/test_testfix_browser.py` runs it. The first eight were run on the code from before the fixes and failed there, and
  pass now: the print-health gauge replaced while it animates (no script error), the time-lapse list staying on screen while the
  switch is flipped and while the printer is slow, "Keep a copy here" as a background copy with progress, the AI shortcut keeping
  its width on hover, a failed camera address falling back to the printer's own camera by itself with a note and no recorded
  error, a lost server shown as nothing at first and as one line once it lasts more than ten seconds, six copies started at once with the next request
  still answered in 3 ms, and an idle printer with the 3D twin on screen (10 freezes over 200 ms, 4,044 ms in all, in ten idle
  seconds before; none after). The ninth measures the report: its headline and ten closed "Fix first" rows end at 786 px of an
  800 px screen on the sample and at 772 px on a real report, in light and dark, with nothing running off the side at 390 px
  (the earlier layout measured 1,106 px). `tests/test_long_jobs.py` covers the server side with throttled stand-in videos: a copy
  is a background job, a video plays as it arrives and answers Range. `tests/test_slice_diagnosis.py` and
  `tests/test_slicer_bridge.py` cover Orca's exit codes: 4294967196 (Windows) and 156 (macOS, the low byte) read as -100, a
  negative code is a signal and is never converted. Not tested: a real slice on Windows (the cause of the tester's -100 is not
  known; the whole engine output is now kept so the next report shows it), the camera fallback on a real U1's built-in camera,
  and page freezes on a computer with a graphics card (software drawing is slower, so read those figures as the stand-in's).
- **Accessibility** (axe-core 4.10.2, WCAG 2.2 AA and best-practice rules, every place at 1366 px light and
  dark and 390 px light, with demo data, 16 November 2026): three failing rules were found and fixed (the
  Light, Dark and System buttons carried an attribute their role does not allow, the Farm desk schedule and
  the G-code console could not be reached with the Tab key, the Overview progress bar had no name). After
  the fixes no rule fails. An automated check covers part of WCAG; it does not replace a screen-reader test.
- **Protections against other web pages** (a running server probed with curl, 16 November 2026): an unknown
  or rebinding-style Host header answered 421; a cross-site POST and `Origin: null` answered 403; a file
  name with `../` was refused or reduced to a plain name inside the library; the source files and the data
  folder were not served (404); the anti-framing headers were present; a WebSocket request from another
  origin answered 403.
- **The printer connection** in the suite, against a Moonraker stand-in (`tests/fake_moonraker.py`)
  over real sockets: commands, refusals, watch-only mode (no write gets through), sign-in, the
  camera list, pictures and live stream, reconnects, a printer that moved to another address, and
  updates while a print runs.
- **Install, start-up and updates** in the suite on Linux: staging, restart, rollback after a failed
  start, git-copy updates against real git repositories, and the paste blocks kept identical
  everywhere they appear. A real download, restart and health check with the real launcher took
  7 seconds on Linux (6 November 2026).
- **Screens** in Chromium at 1366 px and 390 px wide, checked by the session that changed them: each
  look in light and dark, text contrast measured against WCAG AA, and the online demo at both
  widths.
- **The AI assistant:** a full conversation through a Claude plan (Claude Code 2.1.322) on a demo
  printer on Linux, 12 November 2026: connecting, a cancel after one Approve, homing and heating with
  no approvals, a camera picture, a settings suggestion and the token count. Codex 0.167.2's options,
  model list and "not signed in" answer were read from the program. The key services' addresses
  answered a request without a key the same day. GitHub Models has since been taken off the list:
  GitHub's documentation says GitHub retired it on 30 July 2026. Later on 12 November, through the
  same Claude plan: a question asked in Spanish was answered in Spanish with the demo printer's bed
  reading, and `tools/translate.py` translated five strings into Simplified Chinese with the
  placeholder, link and `M112` unchanged. A stand-in chat service on the test computer drove the
  cost shown before sending, a price and a spending limit on the AI screen, and a conversation that
  built a plate with four holes and a pocket (a closed STL within 0.2% of the exact volume). The same
  stand-in drove a conversation that made a 24-tooth gear (39 mm across, as module 1.5 gives, closed)
  and switched on print watch from the AI screen. Slicing from the chat and print watch's camera
  checks have run only against stand-in engines, cameras and AIs in the suite; no slicing engine or
  real camera was on the test computer. In the suite, stand-in services, stand-in `claude` and `codex` programs and stand-in
  keyrings cover both wire formats, error messages, key storage, redirects and every safety limit.
  The assistant has also run on the real U1 and through a paid API key (see above).
  Panel and AI screen checked at 1366 px and 390 px, light and dark, and in the static online demo,
  with no page errors. [AI assistant](ai-assistant.md).
  Round 5, 12 November 2026, through the same Claude plan on a demo printer: "Take me to the digital
  twin" opened the Printer page at the twin; a phone stand was made, its card's Open it opened the file
  in Files, and the readings came back as a card; a saved conversation reopened after a server restart;
  disconnecting removed every AI shortcut (10 to 0). Sign in with ChatGPT ran against a stand-in for
  OpenAI's sign-in and Responses API in the suite (registration, PKCE, the ID token's signature,
  refresh, sign-out, the plan's usage-limit error; from 25 November each refusal case in its own words:
  plan use not granted, a plan that can't be shared, the usage limit, six sign-in page refusals, a used
  sign-in code and a busy port 1455). Claude
  Code's sign-in ran against a stand-in `claude` program. The stock U1 slicer settings were chosen from
  Snapmaker's own preset list (version 02.03.03.03, in `tests/fixtures`) and saved as a profile against
  stand-in preset files, with a stand-in engine for the test slice. Listing and keeping the printer's
  own videos ran against a stand-in Moonraker answering the `camera` root the way owners report the
  U1's firmware 2.0.0 does.
- **Colour-checker ingestion:** synthetic version 1 messages through the actual local HTTP API and
  a Moonraker stand-in, including identity mismatch, replay, clock changes, expiry, low quality,
  raw-only samples, reassignment and restart. The colour card was checked at both widths in all
  three looks, light and dark, with details and keyboard focus retained on refresh. There were no
  page errors or sideways scrolling; the static demo also passed its browser check.
  [Browser evidence](evidence/colour-sensor-browser.json) and [API contract](colour-sensor-api.md).

### What moves in the 3D twin, and what drives it

Nothing in the picture moves before the printer's own reading says it should. Each moving part, the reading behind it and the test that holds it:

| Moving part | What drives it | Test |
|---|---|---|
| Filament dashes along each tube | The working head's extruder speed reading | `tests/test_twin_fx.py` `test_the_working_heads_speed_is_the_printers_own_reading`, `test_dashes_show_only_while_filament_moves` |
| A spool turning | The filament length that passed, over the spool's radius | `tests/test_twin_fx.py` `test_a_spool_turns_by_the_filament_length_over_its_radius` |
| A load or an unload of filament | A change in the head's filament sensor | `tests/test_twin_fx.py` `test_a_sensor_change_begins_a_feed`, `test_a_feed_eases_in_runs_and_eases_out` |
| The belts | The two CoreXY motors, from the head's drawn position | `tests/test_twin_fx.py` `test_the_belts_run_as_the_two_corexy_motors_do` |
| The chamber light | The cavity LED's own colour | `tests/test_twin_fx.py` `test_the_chamber_light_is_the_leds_own_colour` |
| The head along a print | The G-code's own timeline, re-synced on each reading | `tests/test_twin_sync.py` `test_one_reading_finds_the_exact_moment`, `test_between_readings_it_keeps_in_step`, `test_a_pause_stops_it` |
| The head and bed while homing | The motion the printer reports | `tests/test_twin_homing.py` `test_the_bed_does_not_jump_when_home_is_pressed`, `test_the_real_position_takes_over_when_the_endstop_triggers` |
| The Feed button | Nothing by itself: it sends the command, and the picture waits for the sensor | `tests/test_twin_sure.py` `test_the_feed_button_only_sends_the_command` and `node tools/twin-touch-check.js` (a Feed press with the printer's reading unchanged starts no feed; the old code started one) |
| The layer the picture shows when a person drags the layer slider | The person's choice, never the printer's: it sends nothing and the printer's own layer goes on | `tests/test_twin_layers.py` `test_the_slider_changes_only_the_picture`, `test_an_earlier_layer_says_where_the_printer_is` and `node tools/twin-layers-check.js` |

## Slicing engines

Deja Vu1 runs Snapmaker Orca as a separate program: the Slicer's Engine button downloads Snapmaker's own release, or you choose one you installed. Builds run for real:

| Engine | Version | System |
|---|---|---|
| Snapmaker_Orca | 02.08.01.55 | Linux |
| Snapmaker_Orca | 01.10.01.50 (v2.4.1, the release the Slicer installs) | Linux, Windows |
| OrcaSlicer | 2.4.2 | Linux |

Any other build shows "Not tested" when the Slicer checks it and still slices. Snapmaker_Orca
sliced different heights per head (0.4/0.6 mm nozzles at 0.14/0.28 mm, 0.4/0.8 mm at 0.2/0.4 mm,
two 0.4 mm at 0.1/0.2 mm). OrcaSlicer 2.4.2 sliced multi-object plates, four-tool image tiles,
layered swatches and heightmap reliefs. All three plates of the converted MakerWorld fixture
sliced, each on its own. Details:
[engine support](engine-support.md) and [slicer workspace validation](slicer-workspace-validation.md).

The Slicer (22 November 2026) was checked with a stand-in engine (`tools/stand-in-engine.py`): 54 browser checks in Chromium at 1366 and 390 px, light and dark (`tools/slicer-check.js`), and the engine install against a local stand-in release server (`tests/test_engine_installer.py`). Snapmaker Orca v2.4.1, the release the Engine button downloads, was then run for real on Linux and on Windows (below). Its macOS copy has not been run.

The real Snapmaker Orca engine (v2.4.1 Linux AppImage, build 01.10.01.50, checksum equal to the pin) was run for the first time on 22 November 2026, on Ubuntu 24.04. `python3 tools/engine-selftest.py` passes 9 of 9 steps, and the Slicer's own screen, driven in Chromium against that engine, sliced the 3DBenchy and the Preview drew its G-code (242 layers, line types, 32 min, 12.1 g). That run found that a plate project stored every triangle with its own three corners, which the engine could not slice ("empty layer", exit code -100) for every model except one with whole-number corners; this is fixed and `tests/test_plate_project.py` guards it. The Slicer's camera and keys were measured in Chromium (`tools/slicer-check.js`, now 88 checks): the turn rate, where the view turns, the pan, the wheel step, the six flat views, the arrow steps, copy and paste, the box selection and the key list. The filament picker was driven the same way: a spool, a material, one of the engine's filaments and a colour were chosen, and the G-code the real engine wrote carries that filament's name and colour. **Windows, 22 November 2026, beside the real U1:** the Install engine button installed the Windows zip (4 minutes 3 seconds), and the engine sliced the 3DBenchy (12.7 s), a 20 mm cube and the two-cube plate that then printed to the end. `python3 tools/engine-selftest.py` passed 7 of 9 steps there: the engine's own arrange and orient crash (exit code 3221225477), which the app does not use. **Not run:** the macOS install, the engine on a real graphics card, a trackpad, or a real phone.

## In progress

- **The colour checker** ("Right colour loaded?"). The two boards passed an arrival test on 25 November 2026 (the sensor
  answered, both LEDs lit, all eight bands changed). The comparison logic, the companion API, the calibration, the Confirm Print
  advice, the Pico firmware (run on a computer against stand-in hardware and a model of the sensor), its Wi-Fi route (real
  sockets to the real server), the setup window, the holder generator and the bench report pass their tests; see "Tested with
  stand-ins" below. Not yet done: the firmware on a real Pico W, a real router, Chrome on Windows 11, a printed holder and a bench
  run on real spools. No accuracy figure exists. [Guide](colour-checker.md) and [design](hardware-modules.md)
- **LED dock rings.** The on-screen states exist; the ring driver doesn't. A WLED strip you already
  own can show the same states today.
- **Spool scales.** Planned after the colour checker.
- **Files on the printer, on a real U1.** The list, the pictures, rename, delete, download and Print are tested against a stand-in built from Moonraker's file manager (see below). Not seen on a real U1: that its
  firmware lists, renames, deletes and serves pictures the way Moonraker's source says, and where it keeps the picture a slicer leaves in a file. Sharing a file or a time-lapse to a phone by QR code for a short time is not built.
- **Error codes on a real U1.** The reading follows the firmware's published source and is tested with a
  stand-in. On 22 November 2026 the real U1 paused a print by itself for a dirty bed and went into
  shutdown twice after Halt; the Logbook recorded all three and the error guide explained the Halt
  code as not in Snapmaker's table. That run did not record what the dirty-bed pause looked like on
  the Printer screen or whether its guide opened. [Error codes](error-codes.md)

## Tested with stand-ins

Each of these runs against a stand-in that answers the way the real program, service or device
does. The test files named below passed on 13 November 2026 (Linux, Python 3.13.18); the AR
preview and heavy-model checks ran in Chromium.

- **Files on the printer:** a stand-in printer (`tests/fake_moonraker.py`, built from Moonraker's file manager: a move replaces its destination, the file being printed is refused with 403 "File currently in use",
  a thumbnail's path is relative to the G-code file's folder) holds G-code files, some with the pictures a slicer leaves inside. Over HTTP (`tests/test_printer_files.py`): the list and its limit, the file being printed marked,
  a rename that a taken name cannot spoil (nothing is replaced), the running file refused with no request reaching the printer, a delete of several files that keeps going past a refusal, the printer's 403 worded without
  blaming the API key, watch-only and a switched-off module, hostile paths, pictures served, cached and empty (204), a download with a Range request, and a copy into your Files that never replaces a file you added.
  In Chromium (`tools/printer-files-check.js` through `tests/test_printer_files_browser.py`, 70 checks): the list and pictures, search, sort and the grid remembered after a reload, the selection bar, a rename refused for a
  taken name in words, a delete that asks first, a real download, Print opening Confirm Print, the running file held and released when the print ends, 390 px, dark, no printer and a practice printer saying so in words.
- **Error codes:** a stand-in printer raises problems the way the U1's firmware does (a pause with a code, a stop
  with a code, a standing problem and its clearing, a resume, and a printer without the fields). The printer's
  state, the logbook entry, the notification, the automation rule, the tester report and the assistant follow
  (`tests/test_error_codes.py`, `tests/test_printer_problem_feed.py`, `tests/test_error_guides.py`,
  `tests/test_error_assistant.py`, and the window in Chromium by `tools/errorhelp-check.js` through `tests/test_error_help_browser.py`). The wiki and YouTube are canned there, and the 413-code table is checked for
  consistency. The window, a guide with 10 pictures, the video button and the Care card were checked in Chromium
  at 1366 and 390 px, light and dark, on 21 November 2026. A video's player loaded with its title; playback itself
  did not start in the sandbox's network, so it is unconfirmed. A real U1 raised a code on 22 November 2026 (see "On a real Snapmaker U1").
- **Deja Vu1 remembers (the print record):** files recognised by fingerprint (a renamed copy, a model and the G-code
  sliced from it), the history line, Print it like the time it worked with the heads that changed, the facts from your
  own prints, the layer a print ended on, the AI watch's notes and its first-layer check, run against the stand-in
  printer and the record (`tests/test_recall.py`, 19 tests). Files, Confirm Print and Printer › Prints with the demo
  data were checked in Chromium at 1366 px light and 390 px dark on 25 November 2026. No real U1 has run it.
- **Replaying a print (RECALL.2):** the trace kept while a print runs (a point each layer and every 30 seconds, thinned
  past 3,000 points, carried on after a restart, removed with its print), what a replay plays back and its routes, run
  against the record and the live feed's own start and end (`tests/test_replay.py`, 10 tests). The replay window was
  checked in Chromium at 1366 px light and 390 px dark on 25 November 2026 with demo prints given a trace, an AI watch
  note, a pause and a stand-in time-lapse: the twin, the readings, the chart, the frames, Play, the scrub bar and the
  jump to the failure. No real U1 print has been replayed yet.
- **A second printer and other Klipper printers:** the fleet tests send one action to several
  stand-in printers at once and report each printer's own result (`tests/test_fleet_command.py`).
  A one-head 235 × 235 × 250 mm Klipper printer connects and describes its own size and heads
  (`tests/test_machines.py`).
- **macOS:** the start-at-sign-in file that versions before 24 November 2026 wrote is checked as a valid
  macOS launch file, and Deja Vu1 now takes it away (`tests/test_autostart.py`, `tests/test_idle_stop.py`), and the engine check names macOS for an engine there
  (`tests/test_engine_support.py`). The AI key store runs its macOS Keychain path against a
  stand-in `security` program.
- **Windows:** the server answers every command when started with no window, the way Windows
  starts it in the background (`tests/test_no_window.py`). the engine check reads a Windows build's
  version from its settings file, run against a stand-in engine. When Windows key protection is
  missing, the AI key store falls back to its private file and says so.
- **The community Extended Firmware:** its camera listing, its camera signalling and its web sign-in
  run against the Moonraker stand-in (`tests/test_stock_camera.py`, `tests/test_webrtc_relay.py`,
  `tests/test_discovery.py`).
- **go2rtc low-latency video:** a stand-in go2rtc, and real WebRTC video between two Chromium pages
  ([low-latency camera](low-latency-camera.md)).
- **Spoolman:** spool import against a stand-in built from Spoolman's API source
  (`tests/test_spoolman.py`).
- **WLED and Home Assistant:** stand-in servers that follow each one's own rules
  (`tests/test_outbound.py`), plus refused and unreachable addresses (`tests/test_bridges.py`).
- **Print watch rules (AI.1):** `tests/test_watch_policy.py` (19 tests) runs the watch against a stand-in printer and a scripted AI: each rule for each kind of problem, the AI's own choice, a pause only while printing and only when a second look agrees, the look near the end, the watch log and its pictures surviving a restart and dropping the oldest, marks going with the next look, a rehearsal that pauses and sends nothing, the AI you pick for the watch doing the looking (and the one in use taking over once it is removed), and the routes. `tests/test_ai_assistant_more.py` checks that Short, Normal and Detailed each reach the AI's instructions; both settings were drawn in Chromium at 1366 and 390 px in English and Spanish and saved through the app. In Chromium at 1366 and 390 pixels wide the rules, the looks with their pictures and the marks were drawn without errors or sideways scrolling, and the rehearsal took six JPEG frames of about 120 KB each from a real MP4 video. `tests/test_outbound.py` checks the picture on alerts: an ntfy.sh upload with the words in an RFC 2047 header, a Discord and a Telegram multipart upload read back with Python's own MIME parser and once over a real local connection, a caption kept to Telegram's 1024 characters, and an SVG, empty or oversized picture left off. Not run: a real AI judging a real U1's camera, and a picture sent to the real ntfy.sh, Discord or Telegram.
- **Tailscale and remote access:** a stand-in `tailscale` program answering in Tailscale's own
  formats (`tests/test_remote.py`).
- **AR preview:** a stand-in for a phone's WebXR in Chromium, at desktop and phone sizes with touch
  ([AR preview](ar-preview.md)).
- **Heavy models:** frame times measured in Chromium's software rendering with 200,000 triangles.

## Earlier records

- [Slicer workspace validation](slicer-workspace-validation.md): engine output, plate selection,
  recovery and browser checks for the slicing rounds.
- [Native studio](native-studio-validation.md): the round-two evidence, kept for history.
- [The CHANGELOG](../CHANGELOG.md): what each version changed and how it was checked.
