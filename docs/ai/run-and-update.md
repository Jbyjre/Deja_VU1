# Run, stop, update, back up and remove

Read this when: a person asks how Deja Vu1 starts and stops, how to update or repair it, how to back up or move their setup, or how to remove it.

## What runs

| Part | What it is | When it runs |
|---|---|---|
| The launcher | `start.py`, run by Python. The double-click files `start-windows.bat`, `start-mac.command` and `start-linux.sh` run it. | It starts the server, opens the dashboard, and shows whether everything works. One small copy then stays to restart the server if it crashes and to install updates. It ends with the server. |
| The server | `backend/app.py`. Answers the pages at `http://localhost:8000`. | While the person uses Deja Vu1, and until 5 minutes after its last page closes. |
| The slicing engine | Snapmaker Orca, the person's own copy or the one Deja Vu1 downloaded into its own folder. | Only while a slice is made, at lower priority. |
| The pages | A browser tab, or the installed app window. | While open. Closing them does not harm a print. |

On Windows the launcher and server show in Task Manager as Python or pythonw.exe; on a Mac as Python in Activity Monitor. There is no other service or background helper.

The server uses about 37 MB of memory and under 1% of one processor core, measured on 24 November 2026 in a Linux cloud computer with no printer connected. With a printer connected the work grows with what the printer reports; that was not measured.

## Launcher options

`python3 start.py` with:

- no option: starts apart from the window and shows the window that says when it is ready.
- `--background`: starts without a window; it keeps running after the terminal closes. The paste blocks use it.
- `--foreground`: the supervisor itself (it restarts a crashed server and one that has been silent for about 2 minutes).
- `--check`: checks a running copy and reports ok, note or bad per check.
- `--ensure`: the quiet start-up check an old start-at-sign-in entry used to run. It now only removes such an entry and exits.
- `--from-link`: starts from the `deja-vu1://` link registered by `backend/launch_link.py`.

Output of a background start goes to `backend/data/logs/background.log`. `launcher.log` in the same folder records starts, stops and updates. The supervisor writes `backend/data/supervisor.json` every 5 seconds; a second launcher that finds a fresh note waits.

## When it stops

It stops on its own 5 minutes after its last page closes, once all of these hold:

- no Deja Vu1 page is open on any device (a phone counts),
- no print is running or paused on a real printer,
- nothing is being sliced, no engine install or app update is running, and no time-lapse is being copied.

Then the server and its launcher both end and no Python is left running. A print keeps Deja Vu1 running because it records the print as it happens (time-lapse frames, the print record, filament used). The print itself does not depend on Deja Vu1: the U1 runs its file by itself, and stopping Deja Vu1 during a print does not stop it.

`DEJAVU_IDLE_MINUTES` changes the wait; 0 means never. A server started by hand (`python3 backend/app.py`) or by a test does not stop by itself. **Settings > Updates > Stop Deja Vu1** stops it at once.

## It does not start with the computer

There is no setting for it. Older versions could add a start-at-sign-in entry; starting this version once removes it and says so. By hand:

| System | What an older version may have added | Remove it |
|---|---|---|
| Windows | A Task Scheduler task named Deja Vu1, or `Deja Vu1.cmd` in the Startup folder | Delete the task, or the file in `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup` |
| macOS | `~/Library/LaunchAgents/io.github.jbyjre.dejavu1.plist` | Delete the file and sign out |
| Linux | `~/.config/autostart/deja-vu1.desktop` | Delete the file |

## Start it again

- Double-click the launcher again.
- Or open `http://localhost:8000` or the installed app. When Deja Vu1 is not running, a short page with a **Start Deja Vu1** button starts it.
- Or paste the Start block. It starts the copy in Documents (downloading it first when that folder has no `start.py`), then prints whether Deja Vu1 is ready and fully working, or what is wrong and which block to paste next:

```powershell
$dest = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Deja_VU1'
if (-not (Test-Path "$dest\start.py")) { $ProgressPreference = 'SilentlyContinue'; Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip' -OutFile "$env:TEMP\dejavu1.zip"; Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force }
Set-Location $dest
if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } elseif (Get-Command python -ErrorAction SilentlyContinue) { python start.py --background } else { Write-Host 'Deja Vu1 needs Python 3.8 or newer: https://www.python.org/downloads/' }
```

```bash
[ -f ~/Documents/Deja_VU1/start.py ] || { curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip && python3 -m zipfile -e /tmp/dejavu1.zip ~/Documents/Deja_VU1 && chmod +x ~/Documents/Deja_VU1/*.command ~/Documents/Deja_VU1/*.sh; }
cd ~/Documents/Deja_VU1 && python3 start.py --background
```

## Update

Releases come small and often: every change merged on GitHub becomes a numbered release. Settings, printers and files are not part of one. A safety copy is made first, and the old version comes back if the new one fails to start. A running print does not matter: the printer runs its file by itself, and Deja Vu1 sends it nothing while it restarts (`backend/update_hold.py`; a slice in progress gets 90 seconds).

1. In the app: **Settings > Updates > Version & updates > Check for updates**. When a newer version is found and the copy was started with the launcher, an install button appears (**Install update & restart**, or **Install v<number> & restart** once it knows the version). The box **Look for updates by itself** checks every hour.
2. A git clone: **Update with git** in the same card, or `git fetch` and `git merge --ff-only` by hand.
3. By paste, when the button cannot help (also the repair route). It stops the running copy through `POST /api/app/stop` with `{"for_update":true}`, or by ending its processes, puts the newest release over the folder, and starts it again.

```powershell
$ProgressPreference = 'SilentlyContinue'
$dest = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Deja_VU1'
try { Invoke-RestMethod -Method Post 'http://localhost:8000/api/app/stop' -Body '{"for_update":true}' -ContentType 'application/json' -TimeoutSec 5 | Out-Null; Start-Sleep 2 } catch {}
Get-CimInstance Win32_Process -Filter "Name LIKE 'python%'" | Where-Object { $_.CommandLine -like '*Deja_VU1*app.py*' } | ForEach-Object { $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($_.ParentProcessId)"; if ($p.CommandLine -like '*start.py*') { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }; Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip' -OutFile "$env:TEMP\dejavu1.zip"
Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force
Set-Location $dest
if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } else { python start.py --background }
```

```bash
curl -s -o /dev/null -X POST -H 'Content-Type: application/json' -d '{"for_update":true}' http://localhost:8000/api/app/stop; sleep 2; pkill -f 'Deja_VU1/backend/app.py'
curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip
python3 -m zipfile -e /tmp/dejavu1.zip ~/Documents/Deja_VU1 && chmod +x ~/Documents/Deja_VU1/*.command ~/Documents/Deja_VU1/*.sh
cd ~/Documents/Deja_VU1 && python3 start.py --background
```

Details of the updater:

- Two channels. `stable` is the default and follows releases. `latest` follows the main branch and stages only changed files. Checking for updates is off until the person switches it on in setup or Settings: one small request to GitHub an hour (every 15 minutes on `latest`).
- The app has a **Look after this copy** area in the same card: **Restart**, **Repair files** (puts the published app files back, data untouched), **Safety copy now**, **Stop**. `update-result.json` and `logs/launcher.log` in `backend/data/` record what an update did. A safety copy of settings is also made automatically when the newest is 6 hours old.
- The history of the repository was rewritten on 23 December 2026, with every file the same. A git clone or GitHub Desktop copy made before that cannot pull. `docs/getting-started.md` has the one-time steps (`git fetch origin` then `git reset --keep origin/main` in a terminal). Copies installed from the ZIP or the paste blocks are not affected.

## Back up and restore

- Backup: **Settings > Printers & connection > Printer firmware & app recovery > Download full app backup**. It is a ZIP of Deja Vu1's data: library and original files, file index and thumbnails, printer registry, queues, automations, per-printer maintenance logs, tool and spool records, measured recipes, working presets, settings and saved time-lapse frames. It is not a printer firmware or configuration backup. API keys, notification tokens and credentials in URLs are left out; the manifest lists what was left out. Uploaded files and camera pictures are kept as they are, so store the ZIP privately.
- Limits: it refuses data that changes during the capture, files over 64 MB, more than 10,000 files, over 512 MB unpacked, or a ZIP over 256 MB. A bigger setup needs an offline copy of the whole `backend/data/` folder while the app is stopped. Nothing is silently cut.
- Restore does not replace existing data. **Preview a backup**, choose a version 2 full backup ZIP, review the differences, then **Create a separate restored copy**. The person stops the running app and double-clicks **Start restored app.command** (macOS, Linux) or **Start restored app.bat** (Windows) in the recovery folder shown on screen. Recovery turns off automations, queue advancement, Auto-print, notifications and external bridges until the person reviews them, and credentials must be entered again. The original data and the ZIP stay intact. Linux preview, restore and the generated launcher were tested; the Windows and macOS launchers were generated but not executed.
- Making a backup before the first update is a good habit to suggest.

## Move to another computer

1. Back up as above, or copy `backend/data/` with the app stopped.
2. Install on the new computer (`install.md`).
3. Restore from the backup, or put the copied `backend/data/` into the new installation's `backend/` folder.
4. Re-enter credentials, check each printer's address, and check the slicing engine; an external engine path may need selecting again.

`DEJAVU_DATA_DIR` points `backend/data/` somewhere else for one start.

## Remove it

1. Settings > Updates > Stop Deja Vu1.
2. Back up first if the setup matters: the folder `backend/data/` holds everything personal, including the engine under `backend/data/engine/`.
3. Delete the `Deja_VU1` folder.
4. Remove an old start-at-sign-in entry if an older version added one (table above).
5. The dashboard installs nothing on the printer. If the person put the printer-screen app on it, the **Printer screen** page has **Back to Snapmaker's screen**, **Snapmaker's screen for good** and **Take Deja Vu1 off the printer** (`docs/on-printer.md`). Do that before deleting the folder.

The launcher registers a `deja-vu1://` link handler (`backend/launch_link.py`). The guides do not describe removing it.

## Away from home

Never forward the dashboard's port through a router. The person installs Tailscale on the computer and the phone, signs in to the same account, and turns on **Settings > Phone & away > Away from home**; the phone then opens a private `https://...ts.net` address on any network. Cloudflare Access is the alternative. `docs/remote-access.md` has both, and `DEJAVU_ALLOWED_HOSTS` takes a custom domain.
