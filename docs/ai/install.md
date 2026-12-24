# Install and start

Read this when: a person asks you to install, start, repair or move Deja Vu1, or asks why it is not running.

## Know this first

- Deja Vu1 runs on the person's computer. Python 3.8 or newer is the only requirement. It uses the standard library only, so there is no `pip install`, no Node and no build step.
- The folder the person downloads is the whole installation. Their printers, settings and files live inside it, in `backend/data/`. They should keep the folder, normally in Documents.
- The dashboard opens at `http://localhost:8000`.
- It stops on its own 5 minutes after the last page closes, as long as nothing is printing, slicing, installing an engine or updating. It does not start with the computer. A person who says "it stopped" has usually seen this working as designed: starting it again means double-clicking the launcher or pasting the Start block in `run-and-update.md`.
- Nothing is installed on the printer. Do not tell the person to install anything on it.

## Choose a method

| The person | Method |
|---|---|
| Not a programmer, on Windows, Mac or Linux | A: download the ZIP and double-click |
| Comfortable pasting into PowerShell or Terminal, or on a Mac that blocks the double-click | B: paste one block |
| Wants to read or change the code | C: clone with git |
| Using a Raspberry Pi or a computer with no screen | B or C, then open the address from another device (see "No screen" below) |

## Method A: the ZIP

1. Download https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip
2. Unzip it and move the `Deja_VU1` folder into Documents.
3. Open the folder and double-click the file for the computer:
   - Windows: `start-windows.bat`. With no Python, its window offers to install it with winget (Windows' own installer); the person presses Y. Without winget it gives three short steps for python.org; the person ticks "Add python.exe to PATH" when the installer asks. If a blue "Windows protected your PC" box appears, press **More info**, then **Run anyway**.
   - Mac: `start-mac.command`. The first time, macOS blocks a file from the internet: **System Settings > Privacy & Security**, scroll down, **Open Anyway**, confirm. If macOS offers the command line developer tools, press **Install**: they include Python.
   - Linux or Raspberry Pi: `start-linux.sh`. If it opens as text instead of running, open a terminal in the folder and run `python3 start.py`.
4. The person must not turn off the computer's security to open it.

## Method B: paste one block

The block downloads the newest release into Documents, unpacks it over any copy already there (settings and files stay), and starts it. Run it again at any time to repair the app. The same blocks are in `README.md` and `docs/getting-started.md`; copy them from there if they ever differ from these.

Windows: open **PowerShell** (Windows key, type `PowerShell`, Enter). If there is no Python yet, run `winget install -e --id Python.Python.3.12` first, wait for it to finish, close PowerShell and open it again. Then paste:

```powershell
$ProgressPreference = 'SilentlyContinue'
$dest = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Deja_VU1'
Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip' -OutFile "$env:TEMP\dejavu1.zip"
Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force
Set-Location $dest
if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } else { python start.py --background }
```

Mac, Linux or Raspberry Pi: open a terminal and paste:

```bash
curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip
python3 -m zipfile -e /tmp/dejavu1.zip ~/Documents/Deja_VU1 && chmod +x ~/Documents/Deja_VU1/*.command ~/Documents/Deja_VU1/*.sh
cd ~/Documents/Deja_VU1 && python3 start.py --background
```

If a Mac says the `python3` command needs the command line developer tools, the person clicks **Install**, waits, and pastes the block again.

The Windows block uses PowerShell commands, so it has to run in PowerShell.

## Method C: git

```bash
git clone https://github.com/Jbyjre/Deja_VU1.git
cd Deja_VU1
python3 start.py
```

On Windows use `py -3 start.py`. The default branch is `main`. GitHub Desktop works too: File > Clone repository > URL, then double-click the launcher in the folder. `python3 backend/app.py` starts the server alone, without the launcher, supervisor or idle stop; use it for development, not for a person who wants it to look after itself.

A cloned copy updates from the app (Settings > Updates > Update with git) by fetching and fast-forwarding; it refuses when the person has edited files or made local commits.

## Check that it works

1. The launcher window says whether Deja Vu1 is ready and fully working, or names what is wrong and which block to paste next. The person can close that window afterwards: Deja Vu1 keeps running.
2. `http://localhost:8000` loads the dashboard.
3. From a terminal, the cheapest check is `curl -s http://localhost:8000/api/app/alive` (Windows PowerShell: `Invoke-RestMethod http://localhost:8000/api/app/alive`). A running copy answers JSON with `"alive": true` and its version.
4. `python3 start.py --check` checks a running copy and reports ok, note or bad for each check. The dashboard has the same check as the **Check it all works** button in Settings > Updates > Version & updates.

## First run in the browser

1. The first page offers **Set up & help**; the person can skip it and replay it later from Settings. An optional name stays in that browser and is not sent to the server.
2. **Connect my printer** turns demo data off. Continue in `connect-printer.md`.
3. To look around first, **Try the demo** or Settings > Advanced > **Show demo printers** shows simulated printers. Simulated commands cannot reach a real printer.

## Phone

`troubleshooting.md` covers a phone that cannot open it. The short version: on the computer press **Connect your phone** on the Overview and scan the QR code with the phone's camera. The phone must be on the same home network as the computer and must use the computer's address, never `localhost`, with a colon before the port (`192.168.1.20:8000`).

## No screen (Raspberry Pi, a spare computer)

Set `DEJAVU_NO_BROWSER=1` so the launcher does not try to open a browser, and open `http://<that computer's address>:8000` from another device. Because the server stops itself 5 minutes after the last page closes, a computer meant to stay available can set `DEJAVU_IDLE_MINUTES=0` (0 means never stop). Setting names and meanings are in `configuration.md`. No real Raspberry Pi run is recorded.

## Another port

Port 8000 is the default. If another program holds it, the launcher prints what the server said in `backend/data/logs/background.log`. To use a different port, set the `PORT` environment variable before starting, for example `PORT=8791 python3 start.py`. Both `start.py` and `backend/app.py` read `PORT`. The phone and the browser then use the new number.

## If the install fails

Go to `troubleshooting.md`: Python missing, the macOS or Windows security box, a port in use, and an update that did not take.
