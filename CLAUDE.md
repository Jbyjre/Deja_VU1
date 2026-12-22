# Deja Vu1: notes for AI coding sessions

A local dashboard and model-preparation workspace for Snapmaker U1 printers. It talks to Moonraker,
edits plates, runs a separately installed slicing engine and checks G-code before a print. The
core is standard-library Python and plain HTML/CSS/JS with no build step and no packages. It has
been tested on a real U1 with stock firmware 2.1.2, including a two-colour print to the end on 22 November 2026 (`docs/testing.md`). README.md is the human overview;
this file is the working core. Checked against the code on 8 November 2026: if code and notes
disagree, trust the code and fix the note.

## Start here

1. **Area notes load by themselves.** `.claude/rules/` holds one note per area; Claude Code loads a
   note when you open a file it covers. If you are about to edit an area and its note isn't in your
   context, read it first.

   | Area | Note |
   |---|---|
   | Server, modules, storage, checks before a print | `.claude/rules/backend.md` |
   | Real printers, Moonraker, camera, watch-only | `.claude/rules/printer-link.md` |
   | Slicing engine, profiles, plates, G-code | `.claude/rules/slicing.md` |
   | Install, start-up, updates, releases | `.claude/rules/launcher-and-updates.md` |
   | Screens, looks, sidebar, online demo | `.claude/rules/frontend.md` |
   | The 3D twin | `.claude/rules/twin.md` |
   | Tests | `.claude/rules/tests.md` |
   | README, docs, CHANGELOG, pictures | `.claude/rules/public-text.md` |
   | **The film: every place a new cut has to reach** | `.claude/rules/film.md` |

2. **The private repository `Jbyjre/Deja-VU1-Studio` is attached to every build session.** Its
   `NEXT.md` says what the last one or two sessions did and which cluster comes next (its `CLAUDE.md` loads it by
   itself); `FEATURES.md` holds every feature still to build, in keyword clusters, one per session;
   `context/README.md` says what to read for each task; `STATUS.md` is where the project stands; `context/dependency-map.md`
   (generated) shows what depends on what. Owner preferences, plans and marketing live there, never here.
3. **Never read these whole:** `CHANGELOG.md`, `docs/architecture.md`, `frontend/index.html` (the page's markup,
   128 KB), `llms-full.txt` (400 KB, generated), `docs/ai/generated/code-map.md` (generated) and the generated `frontend/tester-report-sample.html`. Search,
   then read a part with offset and limit. Every other source file is under about 60 KB: the big ones are split into
   parts of one area each (`.claude/rules/frontend.md` and `backend.md`, "Split files"); open only the part you need.

## Skills

Load `anthropic-skills:core` (the owner's standing rules and the source of truth for how every session works) and `anthropic-skills:context-efficient` first in every
session. For any screen, style or picture
of the app, then load `anthropic-skills:frontend-design` and `anthropic-skills:liquid-glass` (Glass
is the default look). For public text, `anthropic-skills:stop-slop`. Others as the job needs
(`context/skills.md` in the private repository).

## Working rules

- The owner is not a programmer. Explain changes in plain words and define each technical term the
  first time you use it. Lead with what works and the next step.
- Verify before you state anything (APIs, paths, counts, claims about the U1 or other products) and
  say plainly what you could not verify. The product has the same rule: it never invents figures.
- Do every part of what is asked, exactly, including counts and formats. Whatever the owner
  emphasises matters most. Before finishing, answer `context/finish-questions.md` (private).
- Read before editing: grep first, then read with offset and limit. Cap command output.
- Never spawn subagents, agent teams or workflows, and never start `/loop`, scheduled or background
  jobs, unless asked in this session. Never change model, effort, fast mode or permission mode
  unless asked. Never subscribe to PR or CI activity, poll checks or turn on auto-merge unless asked.
- Confirm before delete, overwrite, force-push or `reset --hard`.
- **Never push a red pull request.** Before every push run `python3 tools/preflight.py` and, if the change touches tests, a screen or a stylesheet,
  the whole suite once (`python3 -m unittest discover tests`); a test that pins a list (the stylesheet order in `tests/test_dark_theme.py` and
  `tests/test_pagebar.py`, a script order, a count) is changed in the same commit as the list. After the push read the checks once with `python3 tools/preflight.py --after-push`
  (one read, no waiting or polling) and fix a red check at its cause (never skip, delete or loosen a test, never push an empty commit or reopen the pull request to kick a run).
  A new Python test must run on Python 3.8 and skip, not fail, where Node, Playwright or Chromium are missing (CI has Node but not Playwright).
- Every change also shows in the online demo: frontend changes reach it by themselves (check
  `/?demo` on a static server); a new or changed route needs `tools/online-demo/record.py` and
  `frontend/demo/`.
- Study other projects' behaviour, then write your own code. Never copy or closely adapt external
  code (u1-moonraker, u1-klipper, the Extended Firmware, OrcaSlicer and Snapmaker Orca are GPL or
  AGPL; Deja Vu1 is MIT). Never name a studied project as a feature's source in app text, comments,
  the README or commits.
- **Merging:** every session that edits this repository merges its own finished work without being
  told to. Commit on the session's branch, push, open the pull request, check the work (tests,
  screenshots or measurements the task calls for), then merge it with one merge commit. The one
  exception: don't merge when the owner says not to. A merge conflict or a failing required check
  is yours to fix first; if you can't, say what blocks it. Don't wait on pending CI, never
  force-push, and report what merged and how to undo it (`git revert -m 1 <merge commit>`).

## Public text

Pull request titles (they become release notes), merge messages, commits, the CHANGELOG and docs
say what a U1 owner can now do. No personal information: no names, school, location, emails, chat
history or "the owner said". No em dashes, no "not X, it's Y", no stock praise. Never remove or
soften the AI-assistance disclosure. Details: `.claude/rules/public-text.md`.

## Rules the code depends on

- **No invented figures.** Without a connected printer and without `?demo=1`, a data route returns
  exactly `{"connected": false, "demo": false}`.
- **Demo data never reaches a real printer.** Demo and sandbox hooks start with `_sim()`.
- **Module switches are enforced by the server:** a disabled module's routes answer 403; background
  automation, queue advancement, camera capture, time-lapse and filament deduction are gated too.
  An in-flight request cannot be recalled. `ar_preview` is browser-only; pairing is always on.
- **Tester mode is opt-in** (`TESTER_ALWAYS_ON = False` in `backend/modules.py`): off until the person switches it on in
  Settings, its only switch (no tick in setup, no note button on other screens; `_tester_chosen` keeps a deliberate on over
  the version 4 reset of a tester build's automatic on). `DEJAVU_TESTER=0` keeps one run out of the record, locks the switch and makes every
  `/api/tester` route answer 403. The screen says plainly that a report reaches anyone only if the person attaches it to a
  GitHub bug report themselves. It never records in the online demo or without a
  server, keeps everything on the computer (`tester.mask`; answers to the questions are masked too) and sends it nowhere. Never
  add a route that sends it anywhere.
- **Honest controls:** a command the printer refuses is shown as refused, in words.
- **Security:** there is no login. Protection is a Host-header allowlist (421), an Origin and
  `Sec-Fetch-Site` check on POSTs and the WebSocket (403), anti-framing headers and a
  Content-Security-Policy. Never add an exception keyed on a request header; a web page can set it
  (DNS rebinding). A tunnel's domain goes in `DEJAVU_ALLOWED_HOSTS`. Who may use the app is
  `pairing.mode()` (`anyone`, `paired`, `this_computer`; Settings, Security); a route that is not for
  every device checks `_this_computer()` or `_device()`. **A page has no inline handler and no inline
  script** (an `on...=` attribute in markup a script builds fails `tests/test_security.py`: use a
  `data-` attribute and a listener, as `data-hide-on-error` does in `app.js`). A new GET route must
  change nothing the person set (`tools/security-audit.py`). `docs/security.md` is the public threat
  model: change it with the code.
- **Escape** everything that reaches `innerHTML` with `esc()`, including file metadata. Colours
  from files are validated server-side because they end up in style attributes.
- **Accessibility:** `theme.css` loads late, so its reduced-transparency and increased-contrast
  blocks repeat overrides with selectors at least as specific as the rules they override.
- **Translations:** English is the source and the words stay in the page files and the scripts. `frontend/i18n.js` (the first script after
  `theme-boot.js`) puts a language's words on the page from `frontend/strings/<code>.json`; `tools/i18n.py` writes `en.json` from the code and
  runs a round of translation (`docs/translating.md`). Write a whole sentence as one string, never compare on-screen text with an English
  word (use `I18n.same`, `I18n.source` or `I18n.englishText`), and never edit `frontend/strings/*.json` by hand. `node tools/i18n-check.js`
  opens every screen in English and in the pseudo language and fails when a screen is built differently.
- **Updates never wait for a print.** The printer runs its file by itself; Deja Vu1 holds printer
  writes during a restart (`update_hold.py`).
- **Keep README "What has been tested" and `docs/testing.md` honest:** real U1, stand-in printer and
  "not built yet" are different things.

## Commands

```bash
python3 start.py                            # the launcher: starts the server, opens the browser
python3 backend/app.py                      # the server alone, http://localhost:8000 (binds 0.0.0.0)
PORT=8791 python3 backend/app.py            # another port
python3 -m unittest discover tests          # the full suite one after another (50 minutes); tools/test-chunks.py runs three at once, as CI does; count in docs/testing.md
python3 -m unittest tests.test_api          # one module
python3 -m unittest tests.test_api.TestRoutingAndErrors.test_every_file_the_pages_load_is_served
ruff check --select E701,E702 backend tests tools   # must stay clean
python3 tools/preflight.py                  # before EVERY push: the quick checks a red pull request usually comes from (under a minute)
python3 tools/preflight.py --after-push     # after a push: reads the pull request's checks and exits 1 on a red one
python3 tools/build_ai_docs.py              # rewrites the AI docs' generated files (llms-full.txt, docs/ai/generated); --check only reads
python3 tools/online-demo/record.py         # re-record the online demo (about 3 minutes)
python3 backend/maintenance.py              # console demos (also led_status.py, color_check.py)
```

Settings for a start: `PORT` (default 8000), `DEJAVU_ALLOWED_HOSTS` (extra host names, such as a
tunnel domain), `DEJAVU_MOONRAKER_LOG=1` (print every Moonraker exchange), `DEJAVU_SLICER_PATH`,
`DEJAVU_DATA_DIR` (default `backend/data/`), `DEJAVU_NO_BROWSER=1`, `DEJAVU_WINDOW=browser|window|none`,
`DEJAVU_WATCH_ONLY=1` (Settings can't turn it off for that start).

Browser checks in the cloud sandbox: Playwright for Node is installed; launch Chromium with
`executablePath: process.env.DEJAVU_BROWSER || '/usr/bin/chromium'` (or `/opt/pw-browsers/chromium`)
and `args: ['--no-sandbox']`. Turn on demo data by clicking `label[for=demo-toggle]`. Take
screenshots at 1366 px and 390 px and look at them. To mimic the public static host, serve
`frontend/` with any static server; the root should hand over to `welcome.html`.

## Code style

- Python: match the file you are in. One statement per line, about 120 columns at most, comments
  only for the why. GitHub Actions still runs Python 3.8: no parenthesised `with (a, b):`.
- JavaScript: Prettier style with single quotes, two spaces, 120 columns, no trailing commas, arrows
  without parentheses for one argument.
- A formatting-only change proves it: compare syntax trees before and after (Python `ast.dump`,
  JavaScript acorn) and say so in the commit message, then run the whole suite.

## Map in one screen

- `backend/`: `app.py` (the web server: route tables, security, `DejaVuHandler`; its GET and POST answers in
  `app_get.py` and `app_post.py`, helpers in `app_part1.py`), `mock_moonraker.py` (one
  interface for simulated and real printers), `moonraker_client.py` (real printers), `live_feed.py`
  (250 ms tick), `fleet.py`, `print_gate.py` (Confirm Print), `gcode_tools.py`, `slicer_bridge.py`,
  `app_updates.py`, `storage.py`, `modules.py`, `pairing.py` + `access_log.py` + `security_headers.py` (who may use the app, what other devices did, the page policy), `engine_installer.py` + `slicer_working.py` (the Slicer's engine and working profile), `ai_assistant.py` + `ai_providers.py` + `ai_vault.py`
  (the assistant, its safety limits and key storage), `error_codes.py` + `error_guides.py` + `wiki_page.py` + `printer_problems.py` (error codes, with
  the table in `reference/`), and one module per feature.
- `frontend/`: published as the product page and online demo. `index.html` + `app.js` and its six parts (shared
  globals) + one script per feature, `rail.js` (sidebar) last; `welcome.html` (product page);
  `demo/` (the recording); `media/film/` (the film in short pieces, played by `film.js`).
- `tests/`: unittest; `fake_moonraker.py` is a Moonraker stand-in.
- `tools/`: release tools, the online-demo recorder, `readme-images/` (README pictures),
  `engine-fixtures.py`, `i18n.py` + `i18n_scan.py` + `translate.py` (translations), `i18n-check.js`.
- `docs/`: user guides and the evidence (`testing.md`, `slicer-workspace-validation.md`,
  `engine-support.md`). `docs/architecture.md` is the long version of this map.
- Root: `start.py` and the double-click launchers `start-windows.bat`, `start-mac.command`,
  `start-linux.sh`; Cloudflare Pages publishes `frontend/` as https://deja-vu1.pages.dev, and `wrangler.jsonc` only forwards the
  site's old address there (keep its `previews` block, even empty: a branch build fails at once without it; `tools/preflight.py` checks for it).

## Known open issues

- Windows and macOS launcher, autostart and recovery paths are read from documentation and tested
  on Linux only. The app itself, its Windows engine install and a slice on the real engine ran on Windows 11 (22 November 2026, `docs/testing.md`);
  the engine's own arrange and orient crash there (exit 3221225477) and the app does not use them.
- Error codes (`docs/error-codes.md`) follow the firmware's published source and a stand-in printer. A real U1 raised a dirty-bed pause and the
  Halt shutdown on 22 November 2026 and the Logbook recorded both; what the Printer screen showed for the pause was not recorded. Video
  playback was not confirmed in the cloud sandbox (the player loads, the stream does not start).
- The colour checker is built and has run on a real U1. Its figures (22 real spools, 22 December 2026) are in `docs/colour-checker-benchmark.md`; quote one only with its sample. The LED dock rings and spool scales
  are not built; `led_status.py` holds the rings' decision logic and a simulation.
- Heavy models render slowly under software graphics; real-phone performance is unmeasured.

When compacting, keep: the files changed, the test commands and their results, open decisions and
the owner's emphasised requests.
