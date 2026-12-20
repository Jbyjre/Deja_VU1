<div align="center">

<img src="frontend/icon-192.png" width="88" height="88" alt="">

# Deja Vu1

**One screen for every Snapmaker U1 you run, on your computer, your phone and the printer itself.**

[![Latest release](https://img.shields.io/github/v/release/Jbyjre/Deja_VU1?label=release&color=2f6fe4)](https://github.com/Jbyjre/Deja_VU1/releases/latest)
[![MIT licence](https://img.shields.io/badge/licence-MIT-2f6fe4)](LICENSE)
[![Tested on a real U1](https://img.shields.io/badge/tested%20on-a%20real%20U1-2f9e5b)](docs/testing.md)
![Windows, macOS, Linux](https://img.shields.io/badge/Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-lightgrey)
![Python 3.8 or newer](https://img.shields.io/badge/Python-3.8%2B-lightgrey)

**[Download](https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip)** ·
**[Try the online demo](https://deja-vu1.jmath1110.workers.dev/?demo)** ·
[Features](#what-you-get) · [Printer screen](#on-the-printers-own-screen) · [Install](#install) ·
[What was tested](#what-has-been-tested) · [FAQ](#questions) · [Changelog](CHANGELOG.md)

![The Deja Vu1 Printer screen: the 3D twin of a U1 filling the window with each head, the bed and the chamber showing their temperature on the machine and T0 printing, a print card top left, the demo camera picture top right under Halt, and a column of labelled control buttons at the left](docs/img/readme-printer.jpg)

<sub>The Printer screen with the built-in demo printers. Deja Vu1 is an independent project, not made or endorsed by Snapmaker.</sub>

</div>

Deja Vu1 is a free app for Snapmaker U1 owners. You run it on your own computer and open it in a browser, its own
window or your phone. It can also take over the U1's touchscreen, so a printer with no computer nearby still gets it.
There is no account and no cloud.

We tested it on a real U1 with stock firmware 2.1.2 and printed a two-colour plate to the end with it. Snapmaker
sponsored that printer through its Innovation Fund. Each merge publishes a new version, and the app installs it from
Settings when you say so.

## What you get

- **Every printer on one screen.** Up to 12 U1s, with what needs you at the top: a fault, a paused print, a finished
  plate, maintenance that is due.
- **A slicer laid out on the U1's plate.** Drop in STL, 3MF, OBJ or STEP, give each part a head from T0 to T3, slice
  and check every layer. Deja Vu1 installs the Snapmaker Orca engine for you and opens projects from eight
  slicers.
- **A check before every print, never a lock.** Confirm Print reads the file and the printer together. A wrong colour
  in a head or a move past the 270 mm build volume shows with its line number, and **Print anyway** starts it when you
  meant it.
- **A 3D twin that moves with the printer.** It draws your print layer by layer from the G-code. Press a head, a spool
  or the bed to control it.
- **Your AI, your way.** Connect a model on your computer or a key from any of 29 services. Print watch looks at the
  camera and follows your rule. Your own AI can restyle Deja Vu1 in a folder that updates leave alone.
- **Upkeep that counts itself.** Seven maintenance tasks, a logbook, a filament inventory and all 413 of Snapmaker's
  error codes in plain words.
- **The rest:** ten languages, light and dark, alerts to ntfy, Discord or Telegram, a WLED strip, and
  Home Assistant (28 sensors).

<table>
<tr>
<td width="50%"><img src="docs/img/readme-overview.jpg" alt="The Overview: a printer's camera, its state and readings, and a Needs you list ranking a dock error, a paused print and overdue maintenance across three demo printers"><br><sub><b>Overview.</b> Needs you puts what wants a person first.</sub></td>
<td width="50%"><img src="docs/img/readme-slicer.jpg" alt="The Slicer's Prepare page: a 3DBenchy on the U1's plate with move arrows, the heads and settings in a dock at the left and Slice plate at the bottom right"><br><sub><b>Slicer.</b> The U1's own plate, four heads, 122 settings with a note each.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/img/readme-confirm.jpg" alt="Confirm Print listing what it found in the built-in example file: the printer is busy, a move goes past the 270 mm build volume on line 35, and T0 holds orange where the file wants red"><br><sub><b>Confirm Print.</b> What it found, where, and why.</sub></td>
<td width="50%"><img src="docs/img/readme-care.jpg" alt="Maintenance: overdue, due soon and OK counts, seven tasks with progress bars and Mark done buttons, and the error code lookup and logbook at the right"><br><sub><b>Maintenance.</b> Print hours, tool changes and cleaning, per head.</sub></td>
</tr>
</table>

## On the printer's own screen

Deja Vu1 can run on the U1's 480 by 320 touchscreen with no computer switched on. A phone can open the printer's
own page for the rest.

![Six looks on the printer's screen during the same print: Enhanced, Light, Night, Dashboard with dials, Halo with one big ring and Big and simple](docs/img/onprinter-looks.jpg)

- **Seven looks, one colour set.** Every look uses the same calm colours: neutral greys, a light green for the
  highlight and for "fine", amber for "needs a look" and a light red for "stop". The looks change the layout instead:
  *Enhanced* (the default) follows the layout of Snapmaker's own screen (status bar, three square buttons, the filament
  circles, a Start card, and Control with Toolheads and Movement) and adds animation that follows real readings, number
  sheets with presets and a few tools the stock screen lacks; *Light*, *Night* and *High contrast* use that
  layout too, in white cards, a dim night mode or black and white. Every look is flat on purpose: plain cards on a plain
  wall, with no gradients, glow or frosted glass. Others give car-style dials for
  progress, nozzle and bed (*Dashboard*), one big progress ring or huge buttons. A test checks that every word stays readable. *Yours* holds the ones you make.
- **A top bar that stays true.** The nozzle and bed temperatures are read from the printer, turn amber while heating
  and move while they warm; the Wi-Fi bars come from the printer's own signal reading, and the print icon moves while
  a print runs.
- **Every button does something.** Filament shows a drawn spool per head with Feed and Use, Temperatures sets each head
  and the bed with presets for PLA, PETG and TPU, and Calibrate runs the bed map, input shaping and heater tuning with
  each step ticked as the printer reports it. A command the printer refuses is shown as refused, in words. A test
  presses every button on every screen.
- **A few lines to smile at.** When the printer is idle or printing, the home page now and then shows a short line
  like "Layer by layer, like slow lasagna." Settings, Screen, Home lines switches to facts only.
- **Make it yours.** Change any look's highlight colour, corners, text size,
  wall and icons from the printer itself, and undo it all with one press.
- **Mix your own.** Take the layout from one look, colours from a second, the wall from a third and the icons, motion
  and sound from a fourth. The screen draws the mix before you save it.
- **Watch and switch it from your computer.** The Printer screen place shows what the U1's touch screen shows right
  now, copied from the printer itself every second or two while you watch, and says plainly when the picture stops
  being live. Pick a look there and the printer's screen switches to it within a few seconds.
- **The error's video on the printer's screen.** With the optional extra Videos on the printer screen on, Play here
  plays Snapmaker's video for an error code on the U1's own screen, with captions, fetched by yt-dlp and FFmpeg on
  your computer. It starts off, because fetching YouTube videos this way may go against YouTube's terms.
- **Let your AI shape it.** The printer's screen card in Settings gives you a guide to hand your AI (ChatGPT, Claude
  or any other). Your AI writes a small look file with colours, layout and even its own tunes, and one press sends it
  to the printer.
- **A start-up you can read.** While the screen starts, the app's own 3D twin of the U1 swings slowly from side to side
  (pictures of the real twin, played back on the printer). Under it a progress bar moves only when a real step is
  done: the screen ready, the printer found, its heads and heaters read, the firmware ready. If the printer does not
  answer, the words say so and count the seconds.
- **Smooth motion.** A new tab
  fades through as it slides, a sheet rises in over the page, and the screen draws frames quickly only while
  something moves, so the printer's own work keeps its time. Light motion or none suits a quiet room, and the night
  look keeps still.
- **Sound through a USB speaker.** The U1 has no speaker of its own, so a small USB sound adapter and speaker plays
  a soft, bright, chime, wood, retro or music-box tune when a print starts, ends, needs you or stops, and a chime when
  a warm-up reaches its temperatures. Pick which events make a sound, keep nights quiet, or have the printer's light
  flash instead.
- **A queue that waits for you.** Line up to ten files while the printer is busy. When a print ends, the screen offers
  the next one and you start it after clearing the plate; nothing starts by itself.
- **A note for the next person.** Leave "the plate needs a clean" or "back soon, leave it running" on the screen for
  up to three days.
- **A clock face while printing.** Instead of going dark, the screen dims to a big progress ring with the time left.
- **Error codes in plain words.** Each code says what happened, when (head, temperature, layer, file) and what to try,
  with a QR code to the guide. Press **It's fixed** and the screen remembers what worked for next time.
- **Find which part is at fault.** Swap a part between heads and the screen tells you next time whether the fault
  moved with it.
- **Files from any slicer.** Snapmaker Orca, OrcaSlicer, Bambu Studio, PrusaSlicer and Cura files show their time,
  grams and colours, with the slicer's picture when it saved one. A plate project prints the plate you pick.
- **A live twin, three new looks and looks from your own AI.** After two minutes without a touch during a print, the
  screen switches to a drawing of the printer: the head sits where the printer says it is and the print grows layer by
  layer from the G-code file. It draws in three styles (the case, cut away, or an ink drawing with figures) from four
  angles, and you can drag it round. Dots, Timer and Twin are new looks. Your own AI can write a look: copy the
  instructions in the app, paste its answer back, and the printer's screen asks whether to use it.
- **The colour checker on its own.** When the [colour checker](#coming-next-deja-vu1-sense) is built, the screen reads it
  straight from the printer and says when a head holds a different colour than the printer reports.

![The same printer screen showing the start-up with the swinging 3D twin and its progress bar, the Filament sheet with drawn spools, Temperatures with presets, a bed map with its steps ticked, an error explained in plain words and the next print in the queue](docs/img/onprinter-features.jpg)

<img src="docs/img/onprinter-start-up.gif" width="360" alt="The start-up: a 3D drawing of the U1 turns while a progress bar fills as the printer answers, its heads are read and its firmware is ready, then the home page"> <img src="docs/img/onprinter-moving-icons.gif" width="360" alt="The Enhanced look printing, with the moving print and heat icons">

It runs on Snapmaker's firmware with Root Access or on the Extended Firmware, and says which one it found. **Printer
screen** in the sidebar puts it on the printer in four steps, each with a tick that checks itself (the printer
answers, Root Access is on, the files are here, the password), and one button, **Put it on my printer**. The password
is typed in the app and never saved. A restart brings Snapmaker's screen back, and holding a corner for 8 seconds does the same. It
has not run on a real U1 yet. [On the printer's own screen](docs/on-printer.md) ·
[Test it on your U1](docs/u1-test-guide.md)

## Try it without installing

The [online demo](https://deja-vu1.jmath1110.workers.dev/?demo) plays a recording of three demo U1s in your browser.
Halfway through, a filament jam shows up in Needs you. Click anything: nothing there reaches a printer.

## Install

Deja Vu1 runs on Windows 10 or 11, macOS, Linux and a Raspberry Pi with Python 3.8 or newer. It needs nothing on the
printer.

### Download and double-click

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

### Or paste one block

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
[Getting started](docs/getting-started.md) walks through every way, with pictures of each step.

### Connect your printer

**Printers › Add a printer › Find printers on my network**, or type the printer's IP address and press **Test**.
Nothing gets installed on the printer: Deja Vu1 talks to Moonraker, the service every U1 already runs. To look around
before Deja Vu1 can send the printer anything, turn on **Settings › Printers & connection › Watch-only mode** first.
[Connecting a real printer](docs/real-printer.md)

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

## Tester mode is yours to switch on

Tester mode keeps a private record of what went wrong while you use Deja Vu1, so a bug report can say more than "it
broke". It stays off until you turn it on in Settings, Tester mode, and it adds no buttons to the other screens. The record lives on your computer.
Nobody gets it unless you save the report and attach it to a GitHub bug report yourself.
[Test it and send a report](docs/beta-testing.md)

## What leaves this computer

Deja Vu1 sends no usage counts, no analytics and no crash reports, and it needs no account. A connection to the
internet starts with something you did: checking for updates, installing the slicing engine, opening an error code's
guide, playing an error's video on the printer's screen, connecting an AI or an alert service. Settings, Help lists each one and how to stop it, and so does
[What leaves this computer](docs/privacy.md). A test fails if the code can reach an address that list leaves out.

Watch-only mode makes the server refuse every command to a real printer except Halt. Who can use the app is your call in Settings,
Security. [Security](docs/security.md)

## What has been tested

- **On a real U1** (stock firmware 2.1.2, 22 November 2026): live readings and the twin, slicing on Windows, a
  two-colour print run to the end through Confirm Print, pause, resume, skipping an object, cancel, Halt, Restart
  firmware, Watch-only mode, the camera and time-lapses, and the AI assistant.
- **Automated:** 4142 tests passed on 18 December 2026, run with stand-in printers. GitHub Actions runs them on
  Python 3.8, 3.10, 3.12 and 3.13.
- **Not yet on real hardware:** the printer's own screen and its install, sound through a speaker, the colour checker,
  and Windows and macOS start-up, which ran with stand-ins.

[What has been tested](docs/testing.md) keeps every run with its date.

## Coming next: Deja Vu1 Sense

A small sensor that reads the filament in each head, so a spool the printer can't name still gets checked. It is a
Waveshare AS7341 in a printed block with a Raspberry Pi Pico W. The app side is built and tested with stand-ins; no Pico
has run it and no spool has been measured. [The guide](docs/colour-checker.md)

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

## How it's built

Python's standard library and plain HTML, CSS and JavaScript. No packages, no framework, no build step, nothing loaded
from a CDN. The printer's screen draws every pixel itself in Python. Deja Vu1 is written with the help of an AI coding
assistant, [Claude Code](https://claude.com/claude-code), and every change is in the public history.

![By the numbers: 4142 automated tests, a 250 ms server loop target, 12 printers on one dashboard, 0 packages to install beyond Python, 7 maintenance tasks, 28 Home Assistant sensors, 27 printers in the farm sandbox, and the 270 mm per axis U1 build volume its files are checked against](docs/img/explainer-by-the-numbers.jpg)

**Guides:** [Getting started](docs/getting-started.md) · [Connecting a printer](docs/real-printer.md) ·
[Printer screen](docs/on-printer.md) · [Error codes](docs/error-codes.md) · [AI assistant](docs/ai-assistant.md) ·
[Your changes](docs/your-changes.md) · [Slicing](docs/slicing-and-models.md) · [Remote access](docs/remote-access.md) ·
[Backup](docs/backup-and-recovery.md) · [Translating](docs/translating.md) · [For reviewers](docs/for-reviewers.md) ·
[Technical overview](docs/technical-overview.md) · [Architecture](docs/architecture.md)

**Developers:** `git clone https://github.com/Jbyjre/Deja_VU1.git`, then `python3 start.py`. Tests:
`python3 -m unittest discover tests`. [CONTRIBUTING.md](CONTRIBUTING.md) has the house rules, and
[CLAUDE.md](CLAUDE.md) the notes for AI coding sessions.

## Credits and licence

Deja Vu1 is MIT licensed ([LICENSE](LICENSE)). The OrcaSlicer plugin in `orca-plugin/` carries OrcaSlicer's licence,
the GNU AGPL 3.0, for that folder alone. It talks to Moonraker and Klipper, slices with Snapmaker Orca or OrcaSlicer
and quotes Snapmaker's error code table; [CREDITS.md](CREDITS.md) lists each project and its licence.

Snapmaker and U1 are trademarks of Snapmaker. Deja Vu1 is an independent project, not made or endorsed by Snapmaker.
