---
paths:
  - "start.py"
  - "start-windows.bat"
  - "start-mac.command"
  - "start-linux.sh"
  - "backend/app_updates.py"
  - "backend/updates.py"
  - "backend/paste_blocks.py"
  - "backend/autostart.py"
  - "backend/console.py"
  - "backend/launch_link.py"
  - "backend/readiness.py"
  - "backend/desktop.py"
  - "backend/update_hold.py"
  - "frontend/offline.html"
  - "frontend/sw.js"
  - "frontend/versions.js"
  - "frontend/versions.json"
  - "tools/update_blocks.py"
  - "tools/package-update.py"
  - "tools/next-release.py"
  - "tools/release-notes.py"
  - ".github/**"
  - "VERSION"
  - "CHANGELOG.md"
  - "docs/releasing.md"
---

# Installing, starting, updating and releasing

Installing and updating must work every time, including while a print runs.

## Releases

- Every merge to `main` is a release. `.github/workflows/release.yml` runs `tools/next-release.py`
  (next patch number, merged PR titles as the changes), commits `Release <version>` and publishes.
  Don't hand-edit around that commit. A marketing-video merge is not a release: put
  `[marketing video]` in its merge message (checked first).
- Raise `VERSION` by hand only for a named release with its own tour. Then `VERSION`, the top entry
  of `frontend/versions.json` and a `## <version> (<date>): <name>` heading in `CHANGELOG.md` must
  agree (`tests/test_versions.py`). A version's `highlights` become its in-app tour; point each at
  a real element.
- `next-release.py` inserts the new heading above the first `## ` heading, so dated bold paragraphs
  at the top of the CHANGELOG stay above it. Put notes under the release they belong to.
- `titles()` takes a release's words from the merge subject (`Merge #N: title`) or, for GitHub's `Merge pull request #N from ...`, the first body line
  that is not a sign-off (`_TRAILER`: Co-Authored-By, Signed-off-by, Claude-Session and the like). Until 13 December 2026 five versions (0.20.71 to .73, .79, .80) were named after a
  `Co-Authored-By` line and the in-app "Updated to" message said so; `tests/test_versions.py` checks the history and a made-up repository.
- PR titles become release notes: write what a U1 owner can now do.

## Paste blocks

- `backend/paste_blocks.py` is the one source of the Start-and-check and update blocks
  (`tools/update_blocks.py` re-exports it). Copies: README, `docs/getting-started.md`,
  `frontend/index.html` (`data-start-block`, `data-os-block`), `frontend/offline.html`
  (`data-block`) and `frontend/welcome.html`. Keep every copy identical
  (`tests/test_install_blocks.py`). They use `releases/latest/download/Deja_VU1.zip`.
- Two release packages (`tools/package-update.py`): `Deja_VU1.zip` holds every app file and is what updaters from
  0.20.94 on install; `deja-vu1-update.zip` (`--legacy`) leaves out `LEGACY_LEAVES_OUT` (`onprinter`), because updaters
  from before 0.20.89 reject a whole package for one folder they don't know and skip it in Newest files. A new top-level
  app folder therefore goes in `LEGACY_LEAVES_OUT` and `PARTS` in `app_updates.py`, and the backend must start without
  it (`screen_looks.py` shows how); `tests/test_old_copy_updates.py` runs a 0.20.64 updater against the current tree.
- Receiving a release (`unpack`, in versions after 0.20.94) takes any safe name (`release_path`), so a later top-level folder
  installs by itself; `allowed_path` stays the narrower list a package is built from and Newest files downloads. Only a
  name that `escapes()` stops the update; any other odd file is left out and named (`left_out_words`, shown once by
  `versions.js` after the restart). `tests/test_release_left_out.py`.
- `NOT_PACKAGED` in `app_updates.py` (`docs/img/`, `frontend/demo/`) is in no package and no Newest files download: nothing an installed copy runs may read those folders.
- `offline.html` is cached by `sw.js`: bump `OFFLINE_CACHE` when it changes.
- Never change the first lines of `start-windows.bat`: a running batch file is re-read from its old
  position after an update.

## The launcher (`start.py`)

- No flag, `--background` and `--from-link` start apart from the window (`start_in_background`);
  `--foreground` is the supervisor; `--ensure` is the quiet start-up check; `--check` checks a running
  copy. Output goes to `<data>/logs/background.log`.
- The supervisor restarts a crashed server (not exit 0, 75, 3 or a signal) at most `CRASH_LIMIT`
  times in `CRASH_WINDOW`, and one that is running but silent for about 2 minutes. It writes
  `<data>/supervisor.json` every 5 s; a second launcher that finds a fresh note waits.
- The window that starts it watches the helper it started: when the helper quits (the port is taken) and nothing
  answers within `HELPER_QUIT_GRACE` (10 s), the window prints what the helper wrote to `background.log`
  instead of waiting `START_WAIT`.
- The health check matches `DEJAVU_LAUNCH_ID` or the PID, never through a proxy, for up to
  `START_WAIT` (90 s), asking `/api/app/alive` first and falling back to `/api/app/info` on 404.
- **Nothing starts with the computer (24 November 2026: an 8 GB computer is the standard and
  nothing of Deja Vu1 runs while unused).** `autostart.py` now only finds and removes what older versions wrote
  (Windows Task Scheduler task "Deja Vu1" running `pythonw start.py --ensure`, else the Startup folder; macOS
  LaunchAgent; Linux XDG autostart): `autostart.retire()` runs at every start, `start.py --ensure` (what an old
  entry runs) retires the entry and exits 0 without starting anything, and `POST /api/app/autostart` with
  `on: true` answers 410. Never add a way back to start with the computer. Only Linux is exercised in tests.
- **`idle_stop.py`:** every launcher start (`DEJAVU_BACKGROUND=1`) stops 5 minutes (`DEJAVU_IDLE_MINUTES`,
  0 = never) after its last page closed, unless a print
  on a real printer, a slice, an engine install, an app update or a time-lapse copy is under way. It
  exits 0, so the supervisor ends too. A server run by hand or a test never stops by itself.
  `docs/how-it-runs.md` is the owner-facing version.
- `console.py` gives a window-less process a log file and writes through a thread so a paused
  console never blocks a reply. On Windows the server holds its port with SO_EXCLUSIVEADDRUSE.
- `launch_link.py` registers `deja-vu1://`; the command never receives the opened address. Tests
  that start the launcher set `DEJAVU_NO_REGISTER=1`.

## Updates (`app_updates.py`)

- Channels: `stable` (releases, default, checked hourly) and `latest` (main branch, per-file git blob
  hashes; only changed files staged). Git copies update by `fetch` + `merge --ff-only`, refused on
  hand-edited files or local commits, rolled back with `git reset --keep`.
- `_install_update(background=True)` checks only that a launcher exists and no install is running,
  then runs on a thread; `job()` (in `/api/app/info` as `update_job`) carries the step and bytes.
- `apply_update()` in start.py never dies: it catches everything, writes
  `<data>/update-result.json` and `<data>/logs/launcher.log`, and starts the server anyway.
  `apply_pending` removes `pending.json` first so nothing is applied or rolled back twice.
- A print, a pause or a silent printer never decides whether an update installs. `update_hold.py`
  holds printer writes during the restart; a running slice gets `SLICE_GRACE` (90 s).
- `_lock` is held for an instant only (`_check_lock` serialises checks). `_clear_stale_stage`
  removes a staging folder with no journal.
- 0.8.0's Install button crashed in `_require_idle_for_update` (now guarded); 0.8.0 copies need the
  one-paste update once.
- `offline.html` reconnects quietly for 12 s (90 s during an update) before showing Start and the
  paste blocks. `watchForUpdate()` in app.js reloads open pages on a new version or build.
- `desktop.py`: the launcher opens a browser tab, an Edge/Chrome `--app` window or nothing, once per
  start, not after an update restart.
- `POST /api/app/report` (this computer only) is Settings' Copy a report for help: logs, checks and
  printer links with keys blanked. `POST /api/app/ready` (Check it all works, `start.py --check`)
  answers ok / note / bad per check. The server logs only POSTs and refused requests.
- `app.js` `watchServer()` shows the "stopped answering" strip.
