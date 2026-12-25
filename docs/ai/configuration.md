# Configuration

Read this when: a person asks about a port, an environment variable, where their files are, who can reach the dashboard, or how to change a default.

Environment variables are set before the program starts and last for that start only. Mac and Linux: `NAME=value python3 start.py`. Windows PowerShell: `$env:NAME = "value"; python start.py` (or `py -3 start.py`). `generated/switches.md` lists every `DEJAVU_*` name the code reads and where, and `tools/build_ai_docs.py --check` fails when the code reads a name this file does not describe.

## Environment variables a person may set

| Name | Values | What it does |
|---|---|---|
| `PORT` | a port number; default 8000 | The port the dashboard listens on. `start.py` and `backend/app.py` both read it. |
| `DEJAVU_DATA_DIR` | a folder | Uses that folder instead of `backend/data/` for this start. The restored-copy launchers set it. |
| `DEJAVU_ALLOWED_HOSTS` | host names separated by commas | Extra host names the server accepts, such as a tunnel's domain (`printer.example.com`). A request with an unknown Host header gets 421. |
| `DEJAVU_WATCH_ONLY` | `1` | Watch-only mode for this start: the server refuses every write to a printer, and the Settings switch cannot turn it off. |
| `DEJAVU_MOONRAKER_LOG` | `1` (any value except empty or `0`) | Prints every exchange with Moonraker, WebSocket messages included, to the terminal. Redirect with `2> dejavu-log.txt`. Long during a print. |
| `DEJAVU_SLICER_PATH` | a program path | Names the slicing engine (Snapmaker Orca or OrcaSlicer) and skips the search for one. |
| `DEJAVU_NO_BROWSER` | `1` | The launcher does not open a browser or app window. For a computer with no screen. |
| `DEJAVU_WINDOW` | `browser`, `window`, `none` | How the launcher opens the dashboard: a browser tab, its own app window, or nothing. Overrides the saved choice. |
| `DEJAVU_IDLE_MINUTES` | a number of minutes; 0 means never | How long after the last page closes a launcher-started copy waits before stopping itself. Default 5. A copy started by hand does not stop by itself. |
| `DEJAVU_TESTER` | `0` | Keeps one run out of Tester mode and makes every `/api/tester` route answer 403. Tester mode is off unless the person switches it on in Settings. |
| `DEJAVU_DEMO_TROUBLE` | `1` | The practice printers start with a wrong spool and a worn head instead of a calm print. For tests and for recording the online demo. |
| `DEJAVU_RATE_LIMIT` | `0` or `1` | `0` turns the per-device command limit off for one start. `1` turns it on under the test runner. |
| `DEJAVU_IPV4_ONLY` | `1` | Listen on IPv4 only. The default is a dual-stack listener on `::` with IPv4 as well. |
| `DEJAVU_KEY_STORE` | `file` | Keeps AI provider keys in a file only the person's account can open, instead of the computer's keyring. The file is not encrypted. |
| `DEJAVU_ORCA_DIR` | a folder | Points the profile importer at one OrcaSlicer data folder instead of the usual places. |
| `DEJAVU_YTDLP` | a command | The yt-dlp command for Play here (error-code videos on the printer screen). Otherwise yt-dlp on the PATH, then the Python package. |
| `DEJAVU_FFMPEG` | a command | The FFmpeg command for Play here. |
| `DEJAVU_SSH_PROGRAM` | a program path | The `ssh` that the printer-screen setup runs. Default: `ssh` on the PATH. |
| `DEJAVU_SCREEN_LOOKS` | a folder on the printer | Where look files are sent on the printer. Default `/home/lava/printer_data/config/dejavu1/looks`. |

## Set by the launcher or the printer-screen app: leave them alone

| Name | Set by | Meaning |
|---|---|---|
| `DEJAVU_LAUNCHER` | `start.py` | `1` for a server the launcher started. Restart and update from the app need it: without it the app says "This copy was started without the double-click launcher, so it can't restart itself". |
| `DEJAVU_LAUNCHER_VERSION` | `start.py` | The launcher's version, shown in the readiness report. |
| `DEJAVU_LAUNCH_ID` | `start.py` | A random id for one launch. `/api/app/alive` returns it so the launcher can tell its own server from another. |
| `DEJAVU_BACKGROUND` | `start.py` | `1` for a server started without a window. Idle stop is armed only then. |
| `DEJAVU_STARTED_BY` | `start.py` | `mac-app` for a server the Mac app started, `window` for one a Terminal window started. The next start uses it to move Deja Vu1 into the app. |
| `DEJAVU_BACKGROUND_PARENT` | `start.py` | Set while the launcher starts its helper process; it changes the launcher's own message. |
| `DEJAVU_START_ERROR` | `start.py` | A file path. If the server fails to start, its last error line is written there so the launcher can say why after an update. |
| `DEJAVU_NO_REGISTER` | tests | `1` stops the launcher registering the `deja-vu1://` link handler. |
| `DEJAVU_ON_PRINTER` | `onprinter/scripts/phone-page.sh` | `1` when the server runs on the U1 itself. |
| `DEJAVU_FLAG` | the printer-screen app | A flag file's path on the printer. Default `/tmp/dejavu1-use-stock`. |
| `DEJAVU_DIR` | `onprinter/scripts/*.sh`, `backend/on_printer.py` | The folder that holds `backend/` and `onprinter/` on the printer. Default `/userdata/dejavu1`. |
| `DEJAVU_BOOT_FILE`, `DEJAVU_OEM_DEBUG` | `onprinter/scripts/install.sh`, `backend/on_printer.py`, tests | The printer's start-up file for Deja Vu1's screen (default `/etc/init.d/S99dejavu1`) and the marker file that makes the printer keep it through a restart (default `/oem/.debug`). Tests point both at temporary files. |
| `DEJAVU_VTCON_DIR`, `DEJAVU_FBCON_DIR`, `DEJAVU_VCS`, `DEJAVU_CONSOLE_QUIET` | `onprinter/scripts/console-quiet.sh`, `onprinter/scripts/gui-launcher.sh`, tests | Where the printer's text console is switched off: its folder under `/sys` (default `/sys/class/vtconsole`), the cursor's folder (default `/sys/class/graphics/fbcon`), the text it holds (default `/dev/vcs`) and the script the stand-in for Snapmaker's screen runs before it starts it. A printer without them is left alone. |
| `DEJAVU_TROUBLE_LOG`, `DEJAVU_KEEPER_LOG` | `onprinter/scripts/screen-keeper.sh`, `backend/on_printer.py`, tests | The screen's own list of problems (default `screen-trouble.log` in its config folder) and the keeper's short log that survives a restart (default `dejavu1-screen-keeper.log` in Moonraker's `logs` folder, written only where that folder exists). |
| `DEJAVU_SSH_PW`, `DEJAVU_ASK_MARK` | `backend/screen_setup.py` | An `ssh` helper reads the printer's password and records its prompts through these. Never set by hand. |
| `DEJAVU_ENGINE_FEED`, `DEJAVU_ENGINE_PLATFORM` | tests | Point the engine installer at a local release server and pretend to be another system. |

## Where files are

Everything lives in the installation folder, mostly in `backend/data/`:

| Path | What is in it |
|---|---|
| `backend/`, `frontend/` | The program and the pages. Replaced by an update. |
| `backend/data/` | Printers, settings, plates, print record, spools, time-lapse frames and saved files, as plain JSON and files. Updates never touch it. Back it up to keep a setup. |
| `backend/data/modules.json` | Which module switches are on. |
| `backend/data/engine/` | The slicing engine the app installed, with its own `engine-data` folder. |
| `backend/data/logs/launcher.log`, `background.log` | Starts, stops and updates; and what the server printed while it ran in the background. |
| `backend/data/supervisor.json` | Written every 5 seconds by a running supervisor. |
| `backend/data/update-result.json` | What the last update did. |
| `backend/data/slice-receipts.json` | Slice jobs, kept so an interrupted one can be shown as failed. |

`docs/how-it-runs.md` has the owner-facing version of this table.

## Who can reach it

- By default the server listens on every network interface, so a phone on the home network can open it. There is no login.
- **Settings > Security** chooses the rule: any device on the network (`anyone`), this computer and paired devices (`paired`), or only this computer (`this_computer`). With `this_computer` the server listens on `127.0.0.1` only.
- Protections that always apply: a Host-header allowlist (answers 421), an Origin and Sec-Fetch-Site check on every POST and on the WebSocket (answers 403), anti-framing headers, and a Content-Security-Policy with no inline script. Local IP addresses and familiar local host names pass the Host check. `docs/security.md` is the threat model.
- Pairing a phone is device bookkeeping, not a login. A QR code works for 10 minutes and once.
- Do not forward the dashboard's port. Use Tailscale or Cloudflare Access (`docs/remote-access.md`).

## Module switches

Features can be turned off, and the server enforces it: with a module off its routes answer 403 and its background work stops. Add-ons that need something outside Deja Vu1 (a program, a device, another service) switch in Settings, Advanced, Optional extras. A few ordinary settings (camera, time-lapse, continue on another device, Tester mode) switch in their own Settings card. The rest are parts of Deja Vu1 and have no switch on screen. `generated/switches.md` lists every module with its status, its default and where it switches. Tester mode and Videos on the printer screen start off. A restored backup turns automations, queue advancement, Auto-print, notifications and external bridges off until the person reviews them.

## What leaves the computer

Only what the person sets up: update checks and engine downloads from GitHub, an error code's guide from Snapmaker's wiki, the AI service they chose, alerts to ntfy, Discord or Telegram, Home Assistant, WLED and Spoolman if set up, and videos for Play here if switched on. No account, no analytics, no crash reports, no usage counts. A test fails when the code can reach an address that `docs/privacy.md` does not list. Reading `docs/privacy.md` is the way to answer a privacy question.

## Languages and looks

Ten languages (`generated/switches.md`). English is the source; the other nine are machine translated and not yet read by a native speaker. Settings > Look chooses the look and light or dark.
