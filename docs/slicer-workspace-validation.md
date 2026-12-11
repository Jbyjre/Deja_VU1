# Slicer workspace: current validation

Baseline: clean current main `9efb807` (merged PR #44). This record separates real
engine output, file calculations, browser checks, simulated/fake printers and
physical measurements. The workspace rounds ran in a cloud sandbox. Testing on a real U1 is recorded in
[testing.md](testing.md).

> **21 November 2026.** The plate editor and workspace this record measured were replaced by the Slicer (`docs/slicing-and-models.md`). The
> **Engine output** section still describes the engine and stays valid. **Browser and recovery** and **Performance** describe the old plate
> editor; they are kept as history, and the tools they name (`check-slicer-workspace.js`, `benchmark-plate-selection.js`) were removed with it.
> The Slicer's own checks are `tools/slicer-check.js` (a stand-in engine, a real browser) and `tests/test_engine_installer.py`; neither has run the real engine,
> which is what `tools/engine-selftest.py` is for ([engine support](engine-support.md)).

## Engine output

A separately installed Linux build identifies itself as **Snapmaker_Orca
02.08.01.55**. Its downloaded release and exact studied commits/licences are in
a private research report. Preset JSON data matched the release's preset
tree; only its README differed. No engine code, assets or presets are distributed
in this MIT application. Linux test libraries were isolated under `/tmp`.

The bridge verified version/help and the exported option schema, then passed
actual physical-head preferences to private working presets. A successful exit
was not sufficient: output was parsed and pre-flight checked.

| Nozzles T0/T1 | Preferred heights | Model deposition levels T0/T1 | Observed Z steps | Pre-flight |
| --- | --- | --- | --- | --- |
| 0.4 / 0.6 mm | 0.14 / 0.28 mm | 179 / 90 | 0.14 / 0.28 mm | Clear |
| 0.4 / 0.8 mm | 0.2 / 0.4 mm | 125 / 63 | 0.2 / 0.4 mm | Clear |
| 0.4 / 0.4 mm | 0.1 / 0.2 mm | 250 / 126 | T1 has one 0.1 mm initial step, then 0.2 mm | Clear |

Native and exported profiles both require the actual engine capability, four physical slots and a valid exact grid. Unsupported preferences are refused.

Actual positive extrusion moves establish these levels; travel, retraction
recovery and labelled non-model operations are excluded. For the first fixture,
T0's 29.2 mm outer-wall move extrudes 0.78276 mm filament for a declared
0.5 × 0.14 mm strand. T1's 29.37 mm move extrudes 1.90954 mm for a
0.63 × 0.28 mm strand. Rounded-rectangle strand area and 1.75 mm filament area
produce the selected 0.98 material flow ratio in both cases. This checks the
extrusion amount, not just comments. First layers can be finer. Internal bridges
also declare a 0.4 mm round strand on T0; that is not a 0.4 mm object-layer step.

The integration intentionally refuses finer coordination grids below a fitted
nozzle minimum, even where the engine's experimental mode can attempt them.
These tests do not establish every geometry, nozzle/material combination, head
clearance or physical print quality.

Other current engine cases:

- All three selected plates from the historical crashing fixture: 125 layers
  each, clear pre-flight. Engine estimates: 11.89 g / 0.336 h on plate 1;
  5.97 g / 0.217 h on plates 2 and 3.
- Two otherwise identical objects with one versus four walls: the one-wall object
  has no inner-wall moves; the four-wall object has 1,489. Object settings reach
  the actual engine, with clear pre-flight.
- Closed 200,000-triangle, 10,000,084-byte sphere: 200 layers, 11.16 g,
  0.286 h predicted printing, 6.1 seconds external engine execution, clear
  pre-flight. Time/grams are engine predictions, not physical measurements.
- Current four-tool mosaic, synthetic layered colour and closed relief fixtures
  all passed the real engine and pre-flight (6, 8 and 16 layers). The mosaic uses
  T0–T3 model extrusion. Synthetic measurements test geometry/process binding only.

The early engine crashes were traced to process normalization without nozzle
context and an obsolete flow marker becoming an empty vector. Working copies
supply that context and migrate verified standard-flow fields. Another crash
came from a source's two-material identity arrays being indexed for four selected
materials; temporary input now reconciles those slots. Original geometry,
per-part settings, paint and source bytes remain unchanged.

The historical X290/X300 failure came from a generic inherited startup sequence.
Tested native U1 startup macros passed unchanged. Known literal out-of-volume
startup extrusion is refused, and full pre-flight still uses 270 mm limits.
Firmware macros and physical purge behaviour remain unverified.

## Browser and recovery

Chromium 154.0.8037.57 on Debian 13; Python 3.12.14. Checks at 1366 × 900 and
390 × 844 covered two-object edits, arbitrary transforms, tool assignment,
undo/redo, stable focused values through refresh, integrated tools/profiles,
actual slicing, direct layer navigation, tool/speed/event visibility, Confirm
Print entry, plate separation and stale-printer refusal. No horizontal overflow
or page errors were observed. Phone width is emulation, not a physical phone.

Backup preview, checksum validation and a separate recovered copy were exercised
through the browser. Its generated Linux launcher started the app with restored
data and disabled automatic modules. Unit tests cover redaction, corrupted
checksums, path traversal, unlisted files, write failure, original-data protection,
internal path remapping and staged-preview cleanup. Windows/macOS launchers were
not executed. Recovery never replaces the running data directory.

| Screen | Before 1366 | After 1366 | Before 390 | After 390 |
| --- | --- | --- | --- | --- |
| Preparation | [Before](img/slicer-before-workspace-1366.png) | [After](img/slicer-after-workspace-1366.png) | [Before](img/slicer-before-workspace-390.png) | [After](img/slicer-after-workspace-390.png) |
| Tools/settings | [Before](img/slicer-before-settings-1366.png) | [After](img/slicer-after-settings-1366.png) | [Before](img/slicer-before-settings-390.png) | [After](img/slicer-after-settings-390.png) |
| Layer preview | [Before](img/slicer-before-preview-1366.png) | [After](img/slicer-after-preview-1366.png) | [Before](img/slicer-before-preview-390.png) | [After](img/slicer-after-preview-390.png) |

Also inspected: [process desktop](img/slicer-after-process-1366.png),
[process phone](img/slicer-after-process-390.png),
[recovery](img/slicer-recovery-1366.png). Viewport captures show fixed navigation;
they are not full-page mock-ups. Historical round-two pictures remain intact.

## Performance, including regressions

The renderer was Chromium/ANGLE **SwiftShader software graphics**, not a GPU or
physical phone. Same generated workloads, warm-up and viewport sizes before/after.

| Workload | Width | Before mean | After mean |
| --- | --- | --- | --- |
| Select between two objects, 400,000 triangles total | 1366 | 56.98 ms | 0.41 ms |
| Same selection | 390 | 61.66 ms | 0.37 ms |
| Model animation interval, 200,000 triangles | 1366 | 122.4 ms | 178.7 ms |
| Same model animation | 390 | 107.5 ms | 162.1 ms |
| Toolpath animation interval, 60,000 segments | 1366 | 54.8 ms | 55.9 ms |
| Same toolpath animation | 390 | 56.5 ms | 62.4 ms |

Selection no longer reconstructs/uploads unchanged geometry. Its measurement is
synchronous editing work, not end-to-end display latency. Full frame pacing
regressed in this run and remains poor; no smooth large-model rendering claim is
made. A shader experiment showed no reliable benefit and was removed. Tiny render
submission times are not substituted for frame intervals. JSON contains p95,
upload times, renderer details and exact workloads.

## Automated checks and limits

**3021 tests** (Python 3.13.18, 11 December 2026, version 0.20.65 plus the Calibrate sheet): one serial run of 2,872 seconds of test time; 7 tests skipped (MicroPython and the sensor library's source are not installed here); one failed, the 3D twin touch browser check, because the check read a head's tag and what covered it in two steps while heads move (it reads them in one step now and passed in 16 later runs). The run before it, on the same count, failed four: the quoted test count (updated), a tool palette that covered a button on the Printer screen (fixed) and two Slicer browser tests on one step, saving a named set, which passed on their own. 82 tests are new (docs/testing.md). Nothing ran on a real U1. The run before it: 2939 tests (Python 3.13.18, 10 December 2026, version 0.20.64 plus head care): one serial run of 2,971 seconds of test time; 7 tests skipped (MicroPython and the sensor library's source are not installed here); none failed. 55 tests are new (docs/testing.md). Nothing ran on a real U1. The run before it: 2884 tests (Python 3.13.18, 10 December 2026, version 0.20.63 plus bed mesh care): one serial run of 2,862 seconds of test time; 7 tests skipped (MicroPython and the sensor library's source are not installed here); six failed: the quoted test count, a check against server sentences built from English words and the text audit (all three fixed), and the console's browser run (two tests) and the connection orb's browser check, which passed on their own, cause not found. The 23 modules involved ran again, 393 tests, all passed. 68 tests are new (docs/testing.md). Nothing ran on a real U1. The run before it: 2816 tests (Python 3.13.18, 10 December 2026, version 0.20.62 plus the assistant's parts and Slicer plan): 2,812 ran as one serial run of about 2,993 seconds of test time and four tests added after it began ran on their own; 7 tests skipped (MicroPython and the sensor library's source are not installed here). The check on the quoted test count failed as expected and was updated, and three browser checks failed because of one bug in a new upload option (fixed; they and 13 other modules passed on a second run of 262 tests). 65 tests are new (docs/testing.md). Nothing ran on a real U1. The run before it: 2751 tests (Python 3.13.18, 10 December 2026, version 0.20.61 plus Files, On the printer): run as 183 modules of one test file each, one after another in foreground chunks, about 2,704 seconds of test time, 7 tests skipped (MicroPython and the sensor library's source are not installed here). The check on the quoted test count failed as expected and was updated; the colour checker setup window's browser check failed once and passed on a second run of its own module; the Projects browser check failed once because the new card shared a button attribute with it (the new card has its own now) and passed afterwards. 34 tests are new: 29 in `tests/test_printer_files.py` and one in `tests/test_printer_extras.py` against a stand-in printer, and 4 in `tests/test_printer_files_browser.py`. Nothing ran on a real U1 (docs/testing.md). The run before it: 2717 tests (Python 3.13.18, 10 December 2026, version 0.20.60 plus the Slicer's calibration prints and print order): run as 181 modules of one test file each, one after another, about 2,670 seconds of test time. A check on the privacy list, the quoted test count and the connection orb's browser check each failed once and were dealt with; the orb's passed on a second run (docs/testing.md). The run before it: 2671 tests (Python 3.13.18, 10 December 2026, version 0.20.59 plus the touch cards on the 3D twin, its quiet line, the layer slider, supports and the prime tower in the preview, the printers wall and the pre-push check): run as 177 groups of one test file each, one after another, 2,860 seconds of test time, after two serial runs were cut short by the cloud computer restarting. Two Slicer browser tests failed in the groups on one step, saving a named set, as on 1 and 2 December (the cause was not found; they passed in a second run of their own file); the stylesheet-order check in two tests and the quoted test count were out of date and were updated; GitHub's Python 3.8, 3.10, 3.12 and 3.13 jobs passed afterwards (docs/testing.md). The run before it: 2565 tests (Python 3.13.18, 2 December 2026, version 0.20.57 plus the printer-side Security checks, Forget all keys, the connection orb and the G-code console): 2,553 ran as 23 groups of test files one after another before the console work, the 12 added with it passed on their own, and the modules it touched ran again; the groups were followed by a second pass of the modules that failed: a check against server sentences built from English words and a check on the order of the last scripts each found a mistake (both fixed), the test count quoted in the documents was out of date until it was updated, and two Slicer browser tests failed once on one step, saving a named set, as on 1 December (the cause was not found; they passed on a second run and 104 of 104 passed run alone). The run before it: 2492 tests (Python 3.13.18, 1 December 2026, version 0.20.56 plus Settings, Security and the page policy), run as 12 groups of test files one after another and then a second pass of the 11 modules that failed: the quoted test count and two lists of Settings groups were out of date (fixed), one version tour pointed at a removed checkbox (fixed), the browser walk now expects the page policy to refuse the payload it plants itself, two Slicer browser tests failed once on one step, saving a named set (the cause was not found; 104 of 104 passed run alone and in the second pass), one Moonraker client test failed once against its stand-in printer and passed again, and the colour checker setup window's browser check is flaky here as before (docs/testing.md). The run before it: 2424 tests (Python 3.13.18, 29 November 2026, version 0.20.54 plus the Projects part of Files and the privacy list), 2412 of them run as 12 groups of test files one after another and then re-runs of what failed: the quoted test count was out of date (fixed), two of the Slicer's browser checks opened Files and clicked a library card (they open Library now, 104 of 104 passed afterwards), one API test's 15 second limit was shorter than the 16.7 seconds adding the sample files takes on this computer (60 seconds now), and the colour checker setup window's browser check is flaky here, on the unchanged 0.20.54 as well (docs/testing.md); seven tests were skipped because MicroPython and the sensor library's source are not installed on this computer. The run before it: 2352 tests (Python 3.13.18, 27 November 2026, version 0.20.51 plus the colour checker setup entry points), one serial run of 2,201.0 seconds (37 minutes) of test time that had one failure (the quoted test count, fixed afterwards) and five skipped tests (the sensor library check, run on its own against the real source: 5 passed). The run before it: 2350 tests (Python 3.13.18, 27 November 2026, version 0.20.49 plus the colour checker hardening), one serial run of 2,207.1 seconds (37 minutes) of test time that had one failure (the quoted test count, fixed afterwards) and five skipped tests (the sensor library check, run on its own against the real source: 5 passed). The run before it: 2328 tests (Python 3.13.18, 25 November 2026, version 0.20.48 plus the colour checker release), one serial run, 2,344.6 seconds (39 minutes) of test time, with no failures and no test skipped. The run before it, on the same code before three fixes: 2326 tests, 2,345.8 seconds, two failures: the quoted test count and the rule against building a sentence from words. The run before it: 2203 tests (Python 3.13.18, 25 November 2026, version 0.20.44 plus the release that says how well each head fits a colour), one serial run, 2,303.5 seconds (38 minutes) of test time, in which the only failure was this count. The run before it: 2199 tests (25 November 2026), 2,321.7 seconds; the Slicer walk now waits for a saved set before it reads it. The run before it: 2120 tests (25 November 2026, the release that remembers your files). Before that: 2101 tests (Python 3.13.18, 24 November 2026, version 0.20.39 plus the release that added the print record), one serial run, 2,270.8 seconds (38 minutes) of test time in all; 11 tests failed in that run, records this release had to refresh and two checks that timed out under extra load, and the seven modules involved (109 tests) passed on a rerun. The run before it: 2030 tests (Python 3.13.18, 23 November 2026, version 0.20.38 plus the live-run fixes), one serial run, 1,760.3 seconds (29 minutes) of test time in all; the one test that failed in that run, the tester walk's check of the first run, expected seven setup steps and setup now has an eighth, the Language step, so the walk and the test were updated and that module (8 tests) passed on a rerun. The run before it, the day before: 1993 tests (22 November 2026, version 0.20.37 plus the translation setup), one serial run, 1950 seconds (32 minutes 30 seconds), one failure: the test that checks the quoted test count, which still said 1951 in docs/testing.md and passed once the count was updated; the other 1992 passed. The run before it, the same day: 1922 tests (version 0.20.34 plus the Slicer's camera, keys, filament picker and saved settings), one serial run, 1600.9 seconds (26 minutes 41 seconds), one failure: the test that checks the quoted test count, which still said 1911 and passed once the count was updated; the other 1921 passed. The run before it, the same night: 1911 tests, 1672.9 seconds, no failures. The run before that, also the same night: 1911 tests, 1781.1 seconds; six failed (the stylesheet-order test, the browser walk's old set-up card and model panel, a settings-file test that replaced the path where it was not read, a message-text test, a tester code pointer to a removed file, and the Slicer's reload check once under load); each passed after its fix. The run before that: 1882 tests (21 November 2026, error codes), 1685.7 seconds, no failures. The run before that: 1877 tests (before the reconnect reading and the window's browser check were added), 1725.9 seconds; one test failed in that run, the quoted test count, and passed once the count was updated. The run before that: 1806 tests (version 0.20.30 plus the spacing and padding fixes and the stronger text audit), 1545.0 seconds, no failures. The run before that: 1805 tests (before the last two spacing fixes), 1551.7 seconds, no failures. The run before that: 1803 tests (version 0.20.29 plus the Printer room, the glass and text systems and the Overview rebuild), 1553.1 seconds; one test failed in that run, the quoted test count, and passed once the count was updated. The run before that: 1789 tests (version 0.20.27 plus the Printer screen, Overview and frame rebuild), 1275.4 seconds; three tests failed in that run and passed when run again after their fixes. The run before that: 1762 tests (version 0.20.25 plus the SHELL frame), 1379.0 seconds, no failures. The run before it, on slightly earlier code, ran the same 1762 tests with two failures, both in tests written for the frame; both were corrected. The run before that: 1729 tests (Python 3.13.18, 20 November 2026, version 0.20.24 plus the fixes for three tests that failed now and then on GitHub), one serial run, 1290.8 seconds (21 minutes 31 seconds); its one failure was the check that the quoted count is right (it still said 1727), which passed once the number was updated. The run before that: 1727 tests (Python 3.13.18, 20 November 2026, version 0.20.22 plus the tester fix and its replay test), one serial run, 1308.9 seconds (21 minutes 49 seconds); the run had one error, in the test of the failed-slice report, which read Tester mode's event a few milliseconds before the slicing thread wrote it (the job reads "failed" slightly earlier); the test now waits for the event, and the slicer bridge, slice diagnosis and count-check tests (104) passed when run again on their own (39.7 seconds), the count check among them. The run before that: 1726 tests (Python 3.13.18, 19 November 2026, version 0.20.22 plus the tester fix), one serial run, 1305.4 seconds (21 minutes 46 seconds); the check that the quoted count is right failed on that run (it still said 1692) and passed once the number was updated. The run before that: 1692 tests (Python 3.13.18, 18 November 2026, version 0.20.18 plus the page bar), run in four serial parts of 509, 407, 343 and 433 tests (1018 seconds in all); the check that the quoted count is right failed on the first pass (it still said 1681) and passed once the number was updated. The run before that: 1681 tests (Python 3.13.18, 18 November 2026, version 0.20.17 plus the 3D twin following homing), one serial run, 1062.8 seconds; the same check failed on that run (it still said 1674) and passed once the number was updated. The run before that: **1674 tests** (Python 3.13.18, 18 November 2026, version 0.20.15 plus the first-run fixes and the always-on Tester mode with its test round and questions, together), run in two waves of parallel groups: four groups of tests that need no browser (1601 tests, 270 seconds from start to finish), then four groups of browser-driven tests (73 tests, 134 seconds). Together that is 960.2 seconds of test time. The browser walk failed once in the second wave, when a 45-second wait ran out while three other browser groups shared the four processor cores, and passed when run again on its own (82.1 seconds); the total counts that passing run. The run before that, on the Tester mode branch alone: **1665 tests** (Python 3.13.18, 17 November 2026), run in three parts of the test files: 275.4, 420.6 and 382.7 seconds of test time (1078.7 seconds in all). The run before that, on the first-run fixes branch alone: **1621 tests** (Python 3.13.18, 17 November 2026), run as five parallel groups: 1278.8 seconds of test time in all, 516 seconds from start to finish; the check that the quoted count is right failed on that run (it still said 1612) and passed once the number was updated. The run before that: **1612 tests** (Python 3.13.18, 17 November 2026, version 0.20.15 plus Tester mode and its checks), run as one serial run: 1369.6 seconds (22 minutes 50 seconds). The run before that: **1557 tests** (Python 3.13.18, 16 November 2026, version 0.20.14 plus colour calibration, the sensor in Confirm Print, the browser walk and the screen fixes it found), run as five parallel groups (the browser walk on its own): 977.9 seconds of test time in all, about 254 seconds from start to finish; the browser walk's group was run again after its waits were lengthened. The run before that: **1513 tests** (Python 3.13.18, 16 November 2026, version 0.20.11 plus three first-visit fixes), four parallel groups: 868.0 seconds of test time in all, 373 seconds from start to finish. The run before that: **1510 tests in 1126.4 seconds** (Python 3.13.18, 13 November 2026, version 0.20.10 plus the testing-record update). The run before that: **1438 tests in 1147.5 seconds** (Python 3.13.18, 12 November 2026, version 0.20.8 plus the assistant's third round: hole cutting, the cost before sending, translation help; app and demo servers stopped, Claude Code off the path). The run before that: **1408 tests in 1042.3 seconds** (Python 3.13.18, 12 November 2026, version 0.20.8 plus the assistant's second round; app and demo servers stopped). The run before that: **1359 tests in 809.5 seconds** (Python 3.13.18, 11 November 2026, version 0.20.7 plus the AI assistant). Before that: **1316 tests in 780.3 seconds** (Python 3.12.14, 10 November 2026, version 0.20.6 plus companion-sensor ingestion, identity, expiry and status display; app and demo servers stopped, in a cloud sandbox; synthetic messages and a Moonraker stand-in, no physical sensor). The run before that: **1288 tests in 796.5 seconds** (Python 3.13, 9 November 2026, version 0.20.5 plus the twin's filament, spool, belt, light and docking details and the demo's feed and light controls, before their merge; app and demo servers stopped, in a cloud sandbox). The run before that: **1280 tests in 778.6 seconds** (Python 3.13, 9 November 2026, version 0.20.4 plus the 3D twin, online demo and card layout changes, before their merge; app and demo servers stopped, in a cloud sandbox). The run before that: **1267 tests in 891.6 seconds** (Python 3.13, 7 November 2026, version 0.20.3 plus the Glass default, the live sidebar, Spacing, the Windows engine check, restart receipts and plate keyboard commands, before their merge; app and demo servers stopped, in a cloud sandbox; an earlier run of the same code failed one time-lapse test that also fails intermittently on the previous release, fixed afterwards). Before that: **1243 tests in 638.8 seconds** (Python 3.13, 6 November 2026, version 0.20.2 plus updating during a print, the connection fixes and Optional extras, before their merge: updates no longer wait for a print, nothing is sent to a printer while Deja Vu1 restarts, and Settings lists six optional extras; app and demo servers stopped, in a cloud sandbox). Before that: **1182 tests in 801.1 seconds** (Python 3.13, 6 November 2026, version 0.20.1 plus the engine support matrix, before its merge: Check slicer says which engine builds have been run, a changed engine waits for a new check, and a fixture tool repeats the standard slices; app and demo servers stopped, in a cloud sandbox). Before that: **1161 tests in 730.0 seconds** (Python 3.13, 6 November 2026, version 0.20.0 plus the slicing failure report, before its merge: a failed engine check or slice names its cause, says where it stopped and exports one report; app and demo servers stopped, in a cloud sandbox). Before that: **1117 tests in 702.8 seconds** (Python 3.13, 6 November 2026, version 0.20.0 before its merge: the Workbench, Control room and Glass looks; app and demo servers stopped, in a cloud sandbox). Before that: **1111 tests in 587.4 seconds** (Python 3.13, 6 November 2026, version 0.19.0 before its merge: the left sidebar and page links, the dark theme; app and demo servers stopped, in a cloud sandbox). Before that: **1100 tests in 596.7 seconds** (Python 3.13, 5 November 2026, version 0.18.0 before its merge: watch-only mode, the health score held below fair while a start is refused, unknown spool weights, start-time rolls and the bed-clear hold; app and demo servers stopped, in a cloud sandbox). Before that: **1059 tests in 678.4 seconds** (Python 3.13, 3 November 2026, version 0.17.0 before its merge: other networks and moved printers, readings that keep coming mid-print, the printer's files and queue, WebRTC relay; app and demo servers stopped, in a cloud sandbox). Before that: **1040 tests in 648.3 seconds** (Python 3.13, 2 November 2026, version 0.16.0 before its merge: the Printer page's readings and controls, idle and printer-list redesign, the twin's bed; app and demo servers stopped, in a cloud sandbox). Before that: **948 tests in 761.9 seconds** (Python 3.13, 28 October 2026, version 0.13.0 before its merge: the twin following the G-code, colours on four heads, slicer import and notifications; app and demo servers stopped, in a cloud sandbox slower than the earlier machine). Before that: **920 tests in 569.3 seconds** (Python 3.13.17, 27 October 2026, version 0.12.0 before its merge: parts of a screen, Get ready to slice, other Klipper printers and the search fix; app and demo servers stopped). Before that: **904 tests in 793.4 seconds** (Python 3.13.17, 26 October 2026, the `main` branch at version 0.11.0, run in a cloud sandbox that is slower than the earlier machine). Before that: **903 tests in 485.8 seconds** (Python 3.13.17, 26 October 2026, version 0.11.0: Away from home and the glass orb). Before that: **893 tests in 482.6 seconds** (Python 3.13.17, 26 October 2026, version 0.10.0: printer sign-in, camera sources, firmware 2.0.0 file names, phone layout and dot colour). Before that: **879 tests in 469.2 seconds** (Python 3.13, 25 October 2026, version 0.9.0: repair, restart and stop, the update commands and a release with every merge). Before that: **855 tests in 473.3 seconds** (Python 3.13.17, 24 October 2026, after the install-in-one-paste change). Before that: **852 tests in 473.0 seconds** (version 0.8.0: the twin print preview, insights, safety copies, Orca import, device lock and self-check, plus updates for git copies, the desktop window choice, version history, tours and the notification orb). Before that: **832 tests in 473.5 seconds** (the same day, before the two rounds were combined). Before that: **783 tests in 428.9 seconds** (Python 3.13.17, 23 October 2026, after the "technical tools" round added twelve; real sample models make some tests slower). Before that: **771 tests in 147.9 seconds** (Python 3.13.16, after the interface refreshes added twelve), with no app/demo server running. The slicing-workspace run itself passed **759 tests in 128.765 seconds**.
Earlier clean runs passed 758 tests before the final exported-preset regression was added. The prematurely started run was interrupted and is excluded. The clean
run includes five online-demo recording tests. Static-host Chromium checks also
passed at both widths: layers, three plate choices, local-write refusal and no
horizontal overflow or page errors. The refreshed recording contains 243 answers
(119 distinct bodies), 150 seconds of live feed, two events and eight sample files.

Focused suites covered engine orchestration/cancellation, nozzle constraints,
working-preset propagation, source slot repair, malformed archives/XML, calibration
conditions, recovery and existing security. Existing authenticated fake-Moonraker
coverage verifies protocol/refusal handling and camera lifecycle, not hardware.

The online demo was re-recorded for the changed routes; static-host results are
recorded separately below. Updated boards, social cards and workspace/recovery
captures are included. A new layer-preview GIF shows actual interaction with simulated demo files. Older editorial crops and 75-second marketing videos still
need a final pass; no public deployment or stable update package is claimed.

Remaining software limits: complete texture/subdivided-paint semantics, arbitrary
vendor per-part fidelity, edited AR geometry, simultaneous multi-plate editing,
feeder control and geographic terrain/full CAD. Real-phone frame timing,
Windows/macOS engine runs and recovery launchers, and measured colour accuracy
remain unverified.

Evidence: [engine output](evidence/round-three-engine-output.json),
[renderer](evidence/round-three-performance-final.json),
[selection](evidence/round-three-selection-performance.json),
[browser](evidence/round-three-workspace-browser-results.json),
[recovery](evidence/round-three-recovery-browser-results.json).

Static-host evidence: [demo checks](evidence/round-three-static-demo.json) and
[layer-preview GIF](img/slicer-preview.gif).

A final source-save smoke check also removes `crypto.randomUUID` from the browser
API mock: cryptographic source names still work, covering ordinary HTTP LAN
contexts where that newer API is unavailable. Physical phone testing remains open.
