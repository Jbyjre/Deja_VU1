# Deja Vu1

![Run your U1 from any browser: Deja Vu1 on a computer and on a phone, with a 3D twin of a printer in the middle of a print](docs/img/marketing/hero.jpg)

Deja Vu1 is a dashboard and slicer workspace for the Snapmaker U1. It runs on your computer and opens in a browser, in
its own window or on your phone. It reads your printers over your network, so there is no account, no cloud and nothing
to install on the printer. It is free and MIT licensed, and it needs Python 3.8 or newer and nothing else.

The U1 has four toolheads, which makes some mistakes expensive: a wrong colour in a head, a spool in the wrong place,
hours of printing on top of a part that never stuck. Deja Vu1 shows every printer in one place and checks twice: the
file against the printer before the print starts, then the first layer against the file through the printer's camera.
When a print stops anyway, it shows you what happened and can print only the part that is missing.

**[Download](https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip)** · **[Online demo](https://deja-vu1.jmath1110.workers.dev/?demo)** · [Install](#install) · [What has been tested](#what-has-been-tested) ·
[Documentation](#documentation) · [Changelog](CHANGELOG.md)

[![Latest release](https://img.shields.io/github/v/release/Jbyjre/Deja_VU1?label=release&color=2f6fe4)](https://github.com/Jbyjre/Deja_VU1/releases/latest)
[![MIT licence](https://img.shields.io/badge/licence-MIT-2f6fe4)](LICENSE)
[![Tested on a real U1](https://img.shields.io/badge/tested%20on-a%20real%20U1-2f9e5b)](docs/testing.md)
![Python 3.8 or newer](https://img.shields.io/badge/Python-3.8%2B-lightgrey)

Independent project. Not made or endorsed by Snapmaker. It was tested on a real U1 with stock firmware 2.1.2, and a
two-colour print ran to the end with it. Snapmaker sponsored that printer through its Innovation Fund.

## It checks twice

**Before the print,** Confirm Print reads the G-code and the printer together. It lists what is wrong with its line
number: a colour in the wrong head, a move past the 270 mm build volume, a command the firmware refuses. If a spool is
too light it names the layer that spool runs dry on. It also says what the prime tower costs, and which two colours look
alike to someone with colour blindness.

**After the first layer,** the First layer check looks at the bed with the printer's camera. It knows from the file
where each head's colour should be, and says if two spools are swapped, a colour is wrong, or a part is missing or
patchy. It runs by itself and can pause the print. No AI service: camera pictures and arithmetic on your computer.

![The First layer check: two benchies whose spools were swapped, with every spot it judged marked in the colour the file asks for, and the verdict naming T0 and T1](docs/img/marketing/layer-check.jpg)

The plate in that picture is drawn. The check has been tested with drawn pictures and a stand-in printer, and has not
looked through a U1's camera yet. [How it works, what was measured and how to test it on your U1](docs/layer-check.md)

## When a print still stops

**The black box** keeps the last 45 seconds before a stop: camera pictures, the head in use and its temperature. Play it
back, see what the readings show and which head keeps failing, or save it as one file to ask for help with.

**Print only the rest** keeps the half that came out well. Measure it, and Deja Vu1 writes a new print file with only the
layers above it, with each head as warm and as primed as it would have been. Print that, and glue it on.

![Print only the rest: a two-colour print that stopped 20 mm up, with the part you have in grey and the 140 layers still to print in blue, 27 minutes against 1 hour 35 for starting again](docs/img/marketing/finish.jpg)

A separate reader checks every one of these files move by move in the tests. None has been printed on a real U1 yet.
[How both work and when they refuse](docs/when-a-print-stops.md)

## What is in it

- One screen for every printer, up to 12. What needs you sits at the top: a fault, a paused print, a finished plate,
  maintenance that is due.
- A slicer laid out on the U1's plate. Drop in STL, 3MF, OBJ or STEP, give each part a head from T0 to T3 and slice with
  the Snapmaker Orca engine, which Deja Vu1 installs for you. It also opens projects from eight slicers.
- Checks that never lock you out. Print anyway starts the job when you meant it, and the first-layer pause is a
  choice you make.
- The file checks on their own: [check any sliced file](docs/check-gcode.md) from the command line, or on every push
  with the GitHub Action.
- A 3D twin that follows the printer and draws your print layer by layer from the G-code. Press a head, a spool or the
  bed to control it.
- All 413 of Snapmaker's error codes in plain words, with Snapmaker's own text and video.
- Upkeep counted in print hours, with a logbook and a filament inventory.
- Your own AI, if you want one: a model on your computer or a key from any of 29 services. Print watch looks at the
  camera and follows your rule.
- The AI app you already use can [read your printer too](docs/ai-apps.md), over MCP. It starts off, and heating or starting
  a print stays with you.
- [Sounds and radio](docs/sounds-and-radio.md): the tablet in the workshop says "Filament ran out" out loud, and plays
  internet radio until then.
- [In a terminal](docs/terminal.md) over SSH: the heads, the camera and your files, or one command for a script.
- Alerts to ntfy, Discord or Telegram, a WLED strip, Home Assistant (28 sensors), ten languages, light and dark.

<table>
<tr>
<td width="50%"><img src="docs/img/marketing/twin.jpg" alt="The 3D twin of a U1 in the middle of a print, with the temperature on each head, a progress card and a slider that scrubs back through the layers"><br><sub>The twin follows the printer and draws the print layer by layer.</sub></td>
<td width="50%"><img src="docs/img/marketing/confirm.jpg" alt="Confirm Print listing what it found in a G-code file: a move outside the bed, the time, weight and cost, and filament that does not match the printer"><br><sub>Confirm Print lists what it found, with the line number.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/img/marketing/slicer.jpg" alt="The slicer with a 3DBenchy on the U1's plate, a head chosen for the object and a Slice plate button"><br><sub>The slicer works on the U1's own plate, one head per part.</sub></td>
<td width="50%"><img src="docs/img/marketing/errors.jpg" alt="The error help window for code 0002-0523-0000-0038: the code split into level, module, sub-module and issue, Snapmaker's explanation and a link to its video"><br><sub>Type an error code. Snapmaker's explanation comes with it.</sub></td>
</tr>
</table>

## The printer's own screen

Deja Vu1 also comes as a screen app for the U1's 480 by 320 touchscreen, so a printer with no computer nearby still has
the dashboard: status, filament, files, controls and error help, in ten looks. You install it from the dashboard, and
**Back to Snapmaker's screen** undoes it. The pictures here are drawn by the screen app itself.

![Three pages of the U1 touchscreen app: Home with a print running, an error with its steps, and the filament page](docs/img/marketing/screen.jpg)

Earlier versions ran on a real U1 and showed faults: more than one copy drawing at once, a screen that did not stay
on the printer, and messages that said a computer was needed. This release fixes each cause it found, and the fixes are
tested against stand-ins only. [The printer screen guide](docs/on-printer.md) lists what is and is not verified.

## Try it first

The [online demo](https://deja-vu1.jmath1110.workers.dev/?demo) plays a recording of three sample printers in your browser. Click anything: nothing there
reaches a printer.

## Install

Deja Vu1 runs on Windows 10 or 11, macOS, Linux and a Raspberry Pi, with Python 3.8 or newer.

1. Download **[Deja_VU1.zip](https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip)**.
2. Unzip it and move the **Deja_VU1** folder into your Documents folder.
3. Open the folder and double-click the file for your computer:

| Computer | Double-click | The first time |
|---|---|---|
| Windows | `start-windows.bat` | No Python yet? The window offers to install it for you. If a blue "Windows protected your PC" box appears, press **More info**, then **Run anyway**. |
| Mac | `start-mac.command` | macOS blocks files from the internet the first time. Open **System Settings › Privacy & Security**, scroll down, press **Open Anyway** and confirm. If it offers the command line developer tools, press **Install**: they include Python. |
| Linux or Raspberry Pi | `start-linux.sh` | Most systems already have Python 3.8 or newer. |

Your browser opens on Deja Vu1. Close it whenever you like: Deja Vu1 stops by itself once no page has been open for 5
minutes and nothing is under way. To open it again, double-click the same file.
[How Deja Vu1 runs](docs/how-it-runs.md) says what runs and when.

### Connect your printer

**Printers › Add a printer › Find printers on my network**, or type the printer's IP address and press **Test**.
Nothing gets installed on the printer: Deja Vu1 talks to Moonraker, the service every U1 already runs. To look around
before Deja Vu1 can send the printer anything, turn on **Settings › Printers & connection › Watch-only mode** first.
[Connecting a real printer](docs/real-printer.md)

### Paste, update and repair

<details>
<summary><b>Install by pasting one block</b></summary>

On a Mac this is the quickest way, because a file Terminal downloads skips the Privacy & Security step. The block
downloads the newest release into Documents and starts it in under a minute. Run it again any time to repair the app;
your settings and files stay put.

**Windows:** open **PowerShell** (press the Windows key, type `PowerShell`, press Enter). With no Python yet, paste
`winget install -e --id Python.Python.3.12` first, wait for it to finish, then close PowerShell and open it again.
Then paste this block and press Enter:

   ```powershell
   $ProgressPreference = 'SilentlyContinue'
   $dest = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Deja_VU1'
   Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip' -OutFile "$env:TEMP\dejavu1.zip"
   Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force
   Set-Location $dest
   if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } else { python start.py --background }
   ```

**Mac or Linux:** open **Terminal** (Cmd + Space, type `Terminal`, press Enter), paste this block and press Enter:

```bash
curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip
python3 -m zipfile -e /tmp/dejavu1.zip ~/Documents/Deja_VU1 && chmod +x ~/Documents/Deja_VU1/*.command ~/Documents/Deja_VU1/*.sh
cd ~/Documents/Deja_VU1 && python3 start.py --background
```

If your Mac asks to install the command line developer tools, click **Install**, wait, then paste the block again.

Prefer GitHub Desktop? Clone `https://github.com/Jbyjre/Deja_VU1` and double-click the launcher in the folder.
[Getting started](docs/getting-started.md) walks through every way, step by step.

</details>

<a id="update"></a>

<details>
<summary><b>Update in one paste</b></summary>

Updates install from **Settings › Updates**, and it's safe while a print runs: the
printer keeps the file and prints it by itself, and Deja Vu1 sends it nothing until it's back. Your
data stays where it is, a safety copy comes first, and the old version returns if the new one
fails to start.

To update from a terminal instead, open a **new** PowerShell or Terminal window and paste the block
for your computer. If you installed Deja Vu1 somewhere other than Documents, change the
`Deja_VU1` folder in the block. On version 0.8.0, use this block once: that version's Install
button can't install.

Windows:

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

Mac and Linux:

```bash
curl -s -o /dev/null -X POST -H 'Content-Type: application/json' -d '{"for_update":true}' http://localhost:8000/api/app/stop; sleep 2; pkill -f 'Deja_VU1/backend/app.py'
curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip
python3 -m zipfile -e /tmp/dejavu1.zip ~/Documents/Deja_VU1 && chmod +x ~/Documents/Deja_VU1/*.command ~/Documents/Deja_VU1/*.sh
cd ~/Documents/Deja_VU1 && python3 start.py --background
```

</details>

<details>
<summary><b>If Deja Vu1 won't open</b></summary>

Paste one block into a new PowerShell or Terminal window. It starts Deja Vu1 if it isn't running,
then checks the address, the page, the program, its files, demo data, every printer you added,
saved data and updates, and names anything that's wrong with the next block to paste. The offline
page tries to reconnect by itself first and offers a **Start Deja Vu1** button.

Windows:

```powershell
$dest = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Deja_VU1'
if (-not (Test-Path "$dest\start.py")) { $ProgressPreference = 'SilentlyContinue'; Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip' -OutFile "$env:TEMP\dejavu1.zip"; Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force }
Set-Location $dest
if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } elseif (Get-Command python -ErrorAction SilentlyContinue) { python start.py --background } else { Write-Host 'Deja Vu1 needs Python 3.8 or newer: https://www.python.org/downloads/' }
```

Mac and Linux:

```bash
[ -f ~/Documents/Deja_VU1/start.py ] || { curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip && python3 -m zipfile -e /tmp/dejavu1.zip ~/Documents/Deja_VU1 && chmod +x ~/Documents/Deja_VU1/*.command ~/Documents/Deja_VU1/*.sh; }
cd ~/Documents/Deja_VU1 && python3 start.py --background
```

</details>

## What has been tested

- **On a real U1** (stock firmware 2.1.2, 22 November 2026): live readings and the twin, slicing on Windows, a
  two-colour print run to the end through Confirm Print, pause, resume, skipping an object, cancel, Halt, Restart
  firmware, Watch-only mode, the camera and time-lapses, and the AI assistant.
- **Tested with drawn pictures and a stand-in printer:** the first layer check (576 drawn cases with no false alarm
  and no silent miss on 22 December 2026; `python3 tools/layer-check-bench.py`).
- **Tested with practice and stand-in printers:** the black box, Print only the rest, sounds and radio, the terminal and
  the connection for AI apps (22 December 2026).
- **Automated:** 4607 tests passed on 22 December 2026, run with stand-in printers. GitHub Actions runs them on
  Python 3.8, 3.10, 3.12 and 3.13.
- **On a real U1, with faults found:** the printer's own screen and its install (18 and 21 December 2026). The fixes
  since are tested against stand-ins only.
- **Not yet on real hardware:** sound through a speaker, the colour checker, and Windows and macOS start-up, which ran
  with stand-ins.

![What ran on a real U1: a two-colour print finished 80 of 80 layers, corner moves within 0.1 mm, a Halt in 0.13 seconds and a 3DBenchy sliced in 12.7 seconds, next to what has not run on real hardware yet](docs/img/marketing/tested.jpg)

[What has been tested](docs/testing.md) keeps every run with its date, and [Check Deja Vu1 yourself](docs/for-reviewers.md)
lists what you can run. A filament colour sensor for the U1 is in the
works. Its bench test page measures your spools one at a time and writes a report, and
[the colour checker guide](docs/colour-checker.md) says how far it has got.

## What leaves this computer

Deja Vu1 sends no usage counts, no analytics and no crash reports, and it needs no account. A connection to the
internet starts with something you did: checking for updates, installing the slicing engine, opening an error code's
guide, playing an error's video on the printer's screen, searching for a radio station, connecting an AI or an alert service. Settings, Help lists each
one and how to stop it, and so does [What leaves this computer](docs/privacy.md). A test fails if the code can reach an
address that list leaves out.

![Every internet connection Deja Vu1 can make, with what it goes to and when: update checks, the slicing engine install, error guides, the AI you connect, alerts, a model link, Tailscale, the radio, links you click and printer-screen videos](docs/img/marketing/privacy.jpg)

Watch-only mode makes the server refuse every command to a real printer except Halt. Who can use the app is your call in
Settings, Security. [Security](docs/security.md)

Tester mode keeps a private record of what went wrong while you use Deja Vu1, so a bug report can say more than "it
broke". It stays off until you turn it on in Settings, and the record stays on your computer unless you attach it to a
GitHub bug report yourself. [Test it and send a report](docs/beta-testing.md)

## Questions

**Is it free?** Yes, MIT licensed, with nothing to buy and no account.

**Do I need to install anything on the printer?** No. Deja Vu1 talks to Moonraker, which every U1 already runs. The
printer's own screen is an extra you choose.

**Does it replace Snapmaker Orca?** It can slice with the Snapmaker Orca engine. Keep slicing in Orca if you like:
open the file in Deja Vu1, or use the plugin in [`orca-plugin/`](orca-plugin/README.md).

**Does it work with other printers?** Any Klipper printer with Moonraker adds the same way. The plate, twin and checks
are made for the U1.

**Can it break my printer?** It sends ordinary Klipper commands and checks them first: heater limits, the printer's
size, no moves before homing. Watch your first prints, as with any new tool. [Terms of use](docs/terms.md)

**Who made it?** One maker, writing with an AI coding assistant, with help from U1 owners who test it.

## Documentation

| Guide | What it covers |
|---|---|
| [Getting started](docs/getting-started.md) | Every way to install, step by step |
| [Connecting a printer](docs/real-printer.md) | Finding a U1, adding one by address, Watch-only mode |
| [The printer's own screen](docs/on-printer.md) | Installing the touchscreen app, its looks and its limits |
| [First layer check](docs/layer-check.md) | How the camera checks the first layer, its limits and a test to run on your U1 |
| [When a print stops](docs/when-a-print-stops.md) | The black box, and printing only the rest |
| [Check a sliced file](docs/check-gcode.md) | Check G-code from any slicer without the app, or on every push with the GitHub Action |
| [Slicing and models](docs/slicing-and-models.md) | Preparing a plate, the engine and what the slicer reads |
| [Error codes](docs/error-codes.md) | How the error help works and where its text comes from |
| [The AI assistant](docs/ai-assistant.md) | Connecting your own AI and the limits it works inside |
| [Your own AI app](docs/ai-apps.md) | Letting Claude Desktop or another app read your printer, and what it can never do |
| [Sounds and radio](docs/sounds-and-radio.md) | Tunes, spoken alerts, quiet hours and stations |
| [In a terminal](docs/terminal.md) | The full screen over SSH, and commands for scripts |
| [Your changes](docs/your-changes.md) | Restyling Deja Vu1 in a folder that updates leave alone |
| [On your phone away from home](docs/remote-access.md) | Reaching the dashboard from outside your network |
| [Back up and recover](docs/backup-and-recovery.md) | Saving and restoring your data |
| [Translating](docs/translating.md) | Adding or checking a language |
| [What leaves this computer](docs/privacy.md) and [Security](docs/security.md) | Every connection and the threat model |
| [What has been tested](docs/testing.md) | Every run, with its date and what stood in for the printer |
| [Technical overview](docs/technical-overview.md), [Architecture](docs/architecture.md) and [For reviewers](docs/for-reviewers.md) | How it is built and how to check it yourself |

Using an AI assistant to set this up or to work on the code? Give it [`llms.txt`](llms.txt), a short index, or
[`llms-full.txt`](llms-full.txt), which holds the assistant docs and the main guides in one file.
[`docs/ai/`](docs/ai/README.md) has the assistant docs in topics.

## How it is built

Python's standard library and plain HTML, CSS and JavaScript. No packages, no framework, no build step, nothing loaded
from a CDN. The printer's screen draws every pixel itself in Python. Deja Vu1 is written with the help of an AI coding
assistant, [Claude Code](https://claude.com/claude-code), and every change is in the public history.

![By the numbers: 4607 automated tests, a 250 ms server loop target, 12 printers on one dashboard, 0 packages to install beyond Python, 7 maintenance tasks, 28 Home Assistant sensors, 27 printers in the farm sandbox, and the 270 mm per axis U1 build volume its files are checked against](docs/img/explainer-by-the-numbers.jpg)

To work on it, run `git clone https://github.com/Jbyjre/Deja_VU1.git`, then `python3 start.py`. The tests run with
`python3 -m unittest discover tests`. [CONTRIBUTING.md](CONTRIBUTING.md) has the house rules and [CLAUDE.md](CLAUDE.md)
the notes for AI coding sessions.

## Credits and licence

Deja Vu1 is MIT licensed ([LICENSE](LICENSE)). The OrcaSlicer plugin in `orca-plugin/` carries OrcaSlicer's licence,
the GNU AGPL 3.0, for that folder alone. It talks to Moonraker and Klipper, slices with Snapmaker Orca or OrcaSlicer
and quotes Snapmaker's error code table; [CREDITS.md](CREDITS.md) lists each project and its licence.

Snapmaker and U1 are trademarks of Snapmaker. Deja Vu1 is an independent project, not made or endorsed by Snapmaker.
