# Install and start

Read this when: a person asks you to install, start, repair or move Deja Vu1, or asks why it is not running.

## Know this first

- Deja Vu1 runs on the person's computer. It needs Python 3.8 or newer; when there is none, the installer and the double-click files get a private copy for it. It uses the standard library only, so there is no `pip install`, no Node and no build step.
- The app's folder is the whole installation. Their printers, settings and files live inside it, in `backend/data/`. They should keep the folder, normally in Documents (on a Mac, the home folder).
- The dashboard opens at `http://localhost:8000`.
- It stops on its own 5 minutes after the last page closes, as long as nothing is printing, slicing, installing an engine or updating. It does not start with the computer. A person who says "it stopped" has usually seen this working as designed: they open it again from its icon (Start menu, Applications, app menu) or the launcher in its folder.
- Nothing is installed on the printer. Do not tell the person to install anything on it.

## Choose a method

| The person | Method |
|---|---|
| Anyone, on Windows, Mac, Linux or a Raspberry Pi | A: paste one line |
| Would rather not open PowerShell or Terminal | B: download the ZIP and double-click |
| Wants to read or change the code | C: clone with git |
| Using a computer with no screen | A over SSH, then open the address from another device (see "No screen" below) |

## Method A: paste one line

The same line installs, updates, repairs and starts Deja Vu1. It is safe to run again at any time: settings and files stay.

Windows: open **PowerShell** (Windows key, type `PowerShell`, Enter) and paste:

```powershell
irm https://deja-vu1.pages.dev/install.ps1 | iex
```

Mac, Linux or Raspberry Pi: open a terminal and paste:

```bash
curl -fsSL https://deja-vu1.pages.dev/install.sh | sh
```

What it does, in order (`frontend/install.ps1`, `frontend/install.sh`):

1. Finds the copy that ran last. Without one it uses `Documents/Deja_VU1`, or `Deja_VU1` in the home folder on a Mac and when Documents is missing, synced by OneDrive or iCloud, or not writable. A git clone is left as it is.
2. Looks for Python 3.8 or newer. Without one it downloads Python 3.14 for Deja Vu1 alone and compares its SHA-256 (Windows: python.org's embeddable package, in `%LOCALAPPDATA%\DejaVu1\python`; Mac and Linux: python-build-standalone, in `~/Library/Application Support/Deja Vu1/python` or `~/.local/share/deja-vu1/python`). It asks for no administrator rights.
3. Downloads the newest release and compares it with the release's `SHA256SUMS.txt`. Offline, it starts the copy that is there.
4. Stops a running copy, puts the new files in place and starts `start.py --background`, which opens the browser and adds an icon. On a Mac that icon is an app, and the start goes through it. `docs/mac.md` has every question macOS asks.

When it stops, the window says why and what to try. Common cases:

| What the person sees | What to do |
|---|---|
| macOS 26.4 or newer: "Possible malware, Paste blocked", or a question about pasting | It asks that for any command copied from a browser. **Paste Anyway**. |
| `curl: not found` | `wget -qO- https://deja-vu1.pages.dev/install.sh \| sh` |
| The address is blocked on their network | Use `https://raw.githubusercontent.com/Jbyjre/Deja_VU1/main/frontend/install.sh` (or `install.ps1`) in the line. |
| Windows in S mode, or a computer managed by a school or company | It cannot run scripts that are not from the Microsoft Store or allowed by the owner. Use another computer. |

Options, set before the line: `DEJAVU_HOME` (the folder to use), `DEJAVU_NO_START=1` (install only), `DEJAVU_OWN_PYTHON=1` (use a private Python although there is one), `DEJAVU_ZIP` (install this package).

## Method B: the ZIP

1. Download https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip
2. Unzip it and move the `Deja_VU1` folder into Documents (on a Mac, the home folder).
3. Open the folder and double-click the file for the computer:
   - Windows: `start-windows.bat`. If a blue "Windows protected your PC" box appears, press **More info**, then **Run anyway**.
   - Mac: `start-mac.command`. The first time, macOS blocks a file from the internet: **System Settings > Privacy & Security**, scroll down, **Open Anyway**, confirm.
   - Linux or Raspberry Pi: `start-linux.sh`. If it opens as text instead of running, open a terminal in the folder and run `sh start-linux.sh`.
4. Without Python 3.8 or newer, these files get the same private copy as Method A.

The person must not turn off the computer's security for either method.

## Method C: git

```bash
git clone https://github.com/Jbyjre/Deja_VU1.git
cd Deja_VU1
python3 start.py
```

On Windows use `py -3 start.py`. The default branch is `main`. GitHub Desktop works too: File > Clone repository > URL, then double-click the launcher in the folder. `python3 backend/app.py` starts the server alone, without the launcher, supervisor or idle stop; use it for development, not for a person who wants it to look after itself.

A cloned copy updates from the app (Settings > Updates > Update with git) by fetching and fast-forwarding; it refuses when the person has edited files or made local commits.

## Check that it works

1. The launcher window says whether Deja Vu1 is ready and fully working, or names what is wrong and what to paste next. The person can close that window afterwards: Deja Vu1 keeps running.
2. `http://localhost:8000` loads the dashboard.
3. From a terminal, the cheapest check is `curl -s http://localhost:8000/api/app/alive` (Windows PowerShell: `Invoke-RestMethod http://localhost:8000/api/app/alive`). A running copy answers JSON with `"alive": true` and its version.
4. `python3 start.py --check` checks a running copy and reports ok, note or bad for each check. The dashboard has the same check as the **Check it all works** button in Settings > Updates > Version & updates.

## First run in the browser

Setup opens the first time: Welcome, Your printer, Make it yours, Your phone, Ready (on a phone: Welcome, Your printer, Make it yours, Home Screen). Every step can be skipped, and Settings opens it again.

1. **Welcome**: an optional name, which stays in that browser, and how much help the person wants.
2. **Your printer**: the search starts straight away; **Connect** next to a printer reads from it and adds it. Otherwise the person types the address from the printer's screen (Settings, Wi-Fi). Continue in `connect-printer.md` when nothing shows up.
3. To look around first, **Try the demo** in that step or Settings > Advanced > **Show demo printers** shows simulated printers. Simulated commands cannot reach a real printer.

## Phone

`troubleshooting.md` covers a phone that cannot open it. The short version: on the computer press **Connect your phone** on the Overview and scan the QR code with the phone's camera. The phone must be on the same home network as the computer and must use the computer's address, never `localhost`, with a colon before the port (`192.168.1.20:8000`).

## No screen (Raspberry Pi, a spare computer)

The launcher sees that there is no screen, opens no browser and prints the address to open from another device. The server stops itself 5 minutes after the last page closes; on a computer meant to stay available, stop it once and start it with `DEJAVU_IDLE_MINUTES=0 sh start-linux.sh` in its folder (0 means never stop). Setting names and meanings are in `configuration.md`. The install line ran on Ubuntu 24.04 for ARM; no run on a Raspberry Pi itself is recorded.

## Another port

Port 8000 is the default. If another program holds it, the launcher takes the next free port from 8001 to 8020, says so, and keeps using it (`backend/data/port.txt`). To choose one yourself, set the `PORT` environment variable before starting, for example `PORT=8791 python3 start.py`. Both `start.py` and `backend/app.py` read `PORT`. The phone and the browser then use the new number.

## If the install fails

Go to `troubleshooting.md`: Python missing, the macOS or Windows security box, a port in use, and an update that did not take.
