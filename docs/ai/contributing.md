# Changing the code (for an AI assistant that a person asked to do it)

Read this when: a person asks you to change Deja Vu1's code, docs or tests, or to prepare a pull request. For using the app, read `install.md` instead. `CONTRIBUTING.md` in the repository root is the short version for people, and "By area" below says where each part of the code lives and what usually goes wrong there.

## Your part, and the maintainer's

- You change files on a branch of a fork or a clone, run the checks, and open a pull request.
- The maintainer reviews and merges. Do not merge, close or reopen pull requests, force-push, rewrite history, change branch settings, edit workflows, or turn on auto-merge.
- If a check fails, fix its cause. Never skip, delete or loosen a test, and never push an empty commit to start a new run.
- Do not claim a change works on a real printer. Say what you ran and what stood in for the printer (`status-and-evidence.md`).

## Set up

```bash
git clone https://github.com/Jbyjre/Deja_VU1.git
cd Deja_VU1
python3 backend/app.py                  # the server alone, http://localhost:8000
PORT=8791 python3 backend/app.py        # another port
python3 start.py                        # the launcher: starts the server and opens the browser
```

Python 3.8 or newer. There is nothing to install. Run a second copy only on another port with its own `DEJAVU_DATA_DIR`, never on the person's real data folder. `DEJAVU_NO_BROWSER=1` stops the launcher from opening a browser.

To see screens without a printer, turn on demo data (the **Demo data** switch in the header, or **Show demo printers** in Settings, Advanced) or run `python3 tools/stand-in-printer.py` and add the address it prints as a printer.

## Check your work

| Command | What it covers | Time |
|---|---|---|
| `python3 tools/preflight.py` | Every tracked Python file parses as Python 3.8, `compileall`, ruff `E701,E702`, the Cloudflare `previews` block, VERSION against `frontend/versions.json`, and the AI docs being current. Run before every push. | Under a minute |
| `python3 -m unittest tests.test_api` | One test module. Name the module closest to your change. | Seconds to minutes |
| `python3 -m unittest discover tests` | The whole suite (more than 4,000 tests). Run it once before you push. Do not run servers or demos beside it. | Long (tens of minutes) |
| `python3 tools/test-chunks.py` | The whole suite in parallel parts. | Shorter, but heavy on the CPU |
| `ruff check --select E701,E702 backend tests tools` | One statement per line. Must stay clean. | Seconds |
| `python3 tools/preflight.py --after-push` | After you push: reads the pull request's checks once and exits 1 on a red one. Needs `gh`. | Seconds |
| `node tools/browser-walk.js` | Every screen in Chromium at 1366 px and 390 px, light and dark. Needs Node, Playwright for Node and Chromium (`DEJAVU_BROWSER=/path/to/chromium` if it is not at the default path). | Minutes |

A new Python test must run on Python 3.8. It must skip, not fail, where Node, Playwright or Chromium is missing (GitHub's runs have Node but not Playwright). A test that pins a list (the stylesheet order in `tests/test_dark_theme.py` and `tests/test_pagebar.py`, a script order, a count) changes in the same commit as the list.

GitHub Actions runs the suite on Python 3.8, 3.10, 3.12, 3.13, 3.14 and 3.15 for every pull request (`.github/workflows/tests.yml`), and installs the app like a new person would on Windows, macOS and Linux (`tools/install-check.py`), and the release job runs it again before publishing.

## What breaks a pull request most often

1. Syntax newer than Python 3.8: a parenthesised `with (a, b):`, `match`, or `X | Y` in an annotation that runs at import.
2. Two statements on one line (ruff `E701`, `E702`).
3. A test count that no longer matches. Adding a test changes the figure quoted in `README.md`, `docs/testing.md`, `tools/readme-images/README.md` and the By-the-numbers board (`tests/test_public_numbers.py` lists every copy and tells you which is wrong). Re-render the board with `node tools/readme-images/render.js`.
4. The install lines differing between `README.md`, `docs/getting-started.md`, `frontend/welcome.html`, `frontend/index.html` and `frontend/offline.html`. `backend/paste_blocks.py` is the source and `tests/test_install_blocks.py` checks them.
5. A new web address in the code that `docs/privacy.md` does not list (`tests/test_privacy.py`).
6. A new script or stylesheet that changes a pinned load order.
7. A new GET route that changes something the person set (`tools/security-audit.py`).
8. A second web host address appearing anywhere (`tools/demo-address.py` keeps every copy of the demo address identical, and `tests/test_demo_address.py` fails on a second one). Do not add the demo address to new files. Link to the README's "Try it first".
9. The AI docs out of date (below).

## Code style

- Python: match the file you are in. One statement per line, 100 columns, comments wrapped at 79. No parenthesised `with`. Standard library only: do not add a package.
- JavaScript and CSS go through Prettier with the settings in `.prettierrc.json`: two spaces, 100 columns, single quotes in JavaScript, no trailing commas, arrows without parentheses for one argument. No framework, no build step, no CDN (fonts are bundled in `frontend/fonts/`).
- Comments say why, in a line or two. Leave out what the code already shows, headings that repeat the file's name, step numbers, and notes about who changed what (git has that). A file starts with a short note on what it does.
- Markup: no inline handler and no inline script. A script that builds markup with an `on...=` attribute fails `tests/test_security.py`. Use a `data-` attribute and a listener. Escape everything that reaches `innerHTML` with `esc()`, including file metadata.
- Translations: English is the source. Write a whole sentence as one string. Never compare on-screen text with an English word (use `I18n.same`, `I18n.source` or `I18n.englishText`). Never edit `frontend/strings/*.json` by hand: `python3 tools/i18n.py` writes the catalogue and runs a round (`docs/translating.md`).
- **Formatting-only changes** prove themselves by comparing syntax trees before and after (`ast.dump` for Python, acorn for JavaScript), say so in the commit message and run the whole suite.
- Read before editing. Search first, then read a part with an offset and a limit. Do not read `CHANGELOG.md`, `docs/architecture.md`, `frontend/index.html` or `frontend/tester-report-sample.html` whole. The big source files are split by subject and named after it (`twin3d-motion.js`, `slicer-colours.js`), so open the one you need.

## By area

Open the files in the second column first, and run the tests in the last one while you work.

| Area | Where it lives | What usually goes wrong | Nearest tests |
|---|---|---|---|
| Server and routes | `backend/app.py` (route tables, security checks), `app_get.py`, `app_post.py`, `app_shared.py` | A route belongs to a module, and the server answers 403 while that module is off. A big module is split by subject, but every name still imports from the original one: add new code to the file for its subject. Data goes through `backend/storage.py`. | `test_api`, `test_modules`, `test_security` |
| The printer link | `backend/moonraker_client.py` for a real printer, `backend/mock_moonraker.py` for simulated ones | Both answer through one interface, so a new call goes in both. `printer_control.py` checks every value before it becomes G-code, and motion is refused during a print. | `test_moonraker_client`, `test_mock_moonraker`, `test_printer_control` |
| Checks before a print | `backend/print_gate.py`, `backend/gcode_tools.py` | The server checks again when the person presses Start, so a check that exists only on the page is not enough. An unknown weight is `None`, never 0. | `test_print_gate` |
| Slicing | `backend/slicer_bridge.py`, `slicer_working.py`, `engine_installer.py`, `frontend/slicer*.js` | The engine is a separate program: do not bundle it or copy its code. Slicing runs against a stand-in engine in the tests. | `test_slicer_bridge`, `test_slicer_model`, `test_engine_installer` |
| Install, start, update | `frontend/install.ps1`, `frontend/install.sh`, `start.py`, the double-click launchers, `backend/app_updates.py`, `backend/paste_blocks.py` | It has to work during a print and on Windows, macOS and Linux. The release job writes `VERSION`, `frontend/versions.json` and the changelog heading: do not edit them by hand. | `test_app_updates`, `test_update_launcher`, `test_install_blocks` |
| Screens | `frontend/index.html`, `frontend/app.js` and the `app-*.js` files, one script per feature | The order of the scripts and stylesheets in `index.html` matters and is pinned by tests. The scripts share one global scope, so a function in a later file does not exist yet while an earlier one loads. Everything in `frontend/` is published: keep notes and keys out of it. | `test_frontend_refresh`, `test_dark_theme`, `test_pagebar`, `test_i18n` |
| The 3D twin | `frontend/twin3d*.js`, `backend/print_preview.py` | WebGL 2 without a library. Its sizes come from Snapmaker's product photos and profiles, and the card says which are estimates. | `test_twin_sync`, `test_twin_fx`, `test_twin_layers` |
| The printer's own screen | `onprinter/dvscreen/`, `backend/on_printer.py` | It runs on the printer's own Python, so it stays on 3.7 syntax and the standard library. One failed step must never take the screen down. | `test_onprinter_screen`, `test_screen_safety` |
| Tests | `tests/`, `tests/fake_moonraker.py` | Tests use a temporary data folder, never `backend/data/`, and none contacts a real printer or the internet. | |

The longer description of each part is in `docs/architecture.md`. Search it, because it is long.

## Rules the code depends on

The rules that most often catch a change:

1. No invented figures: with no printer connected and demo data off, a data route returns exactly `{"connected": false, "demo": false}`.
2. Demo data does not reach a real printer. Demo and sandbox hooks start with `_sim()`.
3. Module switches are enforced by the server. A disabled module's routes answer 403, and its background work stops.
4. A command the printer refuses is shown as refused, with the reason.
5. Security: there is no login. Never add an exception keyed on a request header (a web page can set one). A tunnel's domain goes in `DEJAVU_ALLOWED_HOSTS`. `docs/security.md` is the threat model: change it with the code.
6. **Tester mode is opt-in** and sends nothing anywhere. Never add a route that sends its record to a server.
7. Updates never wait for a print. Printer writes are held during a restart (`update_hold.py`).
8. Every change shows in the online demo. Frontend changes reach it by themselves. A new or changed route needs `python3 tools/online-demo/record.py` and the files in `frontend/demo/`.

## Licence and sources

Deja Vu1 is MIT. Study other projects' behaviour, then write your own code. Never copy or closely adapt code from GPL or AGPL projects (OrcaSlicer, Snapmaker Orca and the community firmware projects for the U1 among them). Facts about Moonraker, Klipper, Snapmaker's firmware or an outside service come from its source or documentation, are tested against a stand-in built from that source, and the docs say so when something could not be checked. `CREDITS.md` lists what Deja Vu1 talks to, ships and builds on, with each licence.

## Words in the repository

Pull request titles (they become release notes), commit messages, the CHANGELOG and docs say what a U1 owner can now do.

- No personal information: no names, school, location, email addresses or private messages.
- Write plainly. Say what changed, leave out praise, and give the number or the file when there is one.
- Leave the credits in `README.md` and `CREDITS.md` as they are.
- Hardware that is not built (the LED dock rings, the spool scales) is "not built", never working.
- An engine build is "Tested" only with a recorded run (`backend/engine_support.py`).
- Quote a test count and a date only from a run you made, and update every copy.
- Keep `README.md` short. History goes in the CHANGELOG and evidence in `docs/testing.md`.

## The AI docs

`docs/ai/` and `frontend/llms.txt` are for assistants. The files in `docs/ai/generated/`, `docs/ai/all-pages-in-one-file.txt` and `frontend/llms.txt` are produced by `tools/build_ai_docs.py` from the code and from the guides. After you change a route, a module, a script, a test file name, an environment variable, a module switch, a language, or any guide the script lists (it names them in `GUIDES`), run:

```bash
python3 tools/build_ai_docs.py          # rewrites the generated files
python3 tools/build_ai_docs.py --check  # changes nothing, exits 1 if a file is stale or a rule fails
```

Commit the result. `tools/preflight.py` runs the check. A merge conflict in `all-pages-in-one-file.txt` or a file under `generated/` is resolved by running the script again, never by editing it by hand. The script also reads the hand-written files and refuses a dead link, an email address or an advertising word. If you change what the app does, change the matching AI doc in the same pull request.

## Opening the pull request

1. Branch from `main` (the default branch). Name it for the change.
2. Commit with a message that says what a U1 owner can now do.
3. Push, then open the pull request. Fill in the repository's template (`.github/pull_request_template.md`): **What a U1 owner can now do**, **How it was checked**, **Anything a reviewer should know**. The title becomes the release note.
4. In the description, say what ran and what did not: tests, browser checks at 1366 px and 390 px in light and dark, and whether you ran anything on a real printer yourself.
5. Stop. The maintainer merges. Every merge to `main` publishes a release (`docs/releasing.md`).

Bugs and ideas go to GitHub issues (https://github.com/Jbyjre/Deja_VU1/issues), with the templates for a bug, an idea and a printer report. A security problem goes through `SECURITY.md`, not a public issue.
