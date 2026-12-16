<div align="center">

<img src="frontend/icon-192.png" width="88" height="88" alt="">

# Deja Vu1

**One screen for every Snapmaker U1 you run.**

[![Latest release](https://img.shields.io/github/v/release/Jbyjre/Deja_VU1?label=release&color=2f6fe4)](https://github.com/Jbyjre/Deja_VU1/releases/latest)
[![MIT licence](https://img.shields.io/badge/licence-MIT-2f6fe4)](LICENSE)
[![Tested on a real U1](https://img.shields.io/badge/tested%20on-a%20real%20U1-2f9e5b)](docs/testing.md)
![Windows, macOS, Linux](https://img.shields.io/badge/Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-lightgrey)
![Python 3.8 or newer](https://img.shields.io/badge/Python-3.8%2B-lightgrey)

**[Download](https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip)** ·
**[Try the online demo](https://deja-vu1.jmath1110.workers.dev/?demo)** ·
[What it does](#what-you-can-do) · [Install](#install) · [What was tested](#what-has-been-tested) ·
[FAQ](#questions) · [Changelog](CHANGELOG.md)

![The Deja Vu1 Printer screen: the 3D twin of a U1 filling the window with each head, the bed and the chamber showing their temperature on the machine and T0 printing, a print card top left, the demo camera picture top right under Halt, and a column of labelled control buttons at the left](docs/img/readme-printer.jpg)

<sub>The Printer screen with the built-in demo printers. Deja Vu1 is an independent project, not made or endorsed by Snapmaker.</sub>

</div>

Deja Vu1 is a free program for people who own a Snapmaker U1. You run it on your own computer and open it in a
browser, in its own window or on your phone. It shows every printer you have on one screen, slices plates on the U1's
own bed, checks each file against the printer before it starts and keeps count of the upkeep each head needs. There is
no account and no cloud.

**Tested on a real Snapmaker U1** with stock firmware 2.1.2: live readings and the 3D twin, a two-colour plate sliced in
the app and printed to the end through Confirm Print, pause, resume, skipping an object, cancel, Halt, the camera and
time-lapses, and the Printer page controls. Snapmaker sponsored the printer through its Innovation Fund. Every merge
publishes a new version on the [releases page](https://github.com/Jbyjre/Deja_VU1/releases/latest), and the app
installs it from Settings when you say so.

## Why Deja Vu1

- **See what needs you.** Needs you puts a fault, a paused print or a finished plate at the top, for up to 12 printers.
- **Slice on the U1's own plate.** Give each object a head from T0 to T3, slice, then check every layer. Deja Vu1
  installs the Snapmaker Orca engine for you.
- **Check a print before it starts.** Confirm Print reads the file and the printer together and stops a known mismatch,
  such as the wrong colour in a head or a move outside the 270 mm build volume, and tells you why.
- **Watch it in 3D.** A model of the U1 moves with the real one and draws your print layer by layer. Press a head, a
  spool or the bed to control it.
- **Bring your own AI.** Ask about the printer in your own words, let print watch keep an eye on the camera, or have your
  AI change how Deja Vu1 looks and works, in a folder every update leaves alone.
- **Yours, on your computer.** Python and nothing else to install, ten languages, and nothing leaves your computer
  unless you start it.

![The Deja Vu1 Overview: the selected printer's camera showing the whole picture, with its state, progress, time left and readings under it, a Needs you list ranking a dock error, a paused print and overdue maintenance across three demo printers, and every printer in a list at the side](docs/img/readme-overview.jpg)

<sub>The Overview with the built-in demo printers. **Needs you** puts a dock error, a paused print
and overdue maintenance at the top.</sub>

## What you can do

### Add your printers

![Settings, Printers and connection: the Add a printer card open with Find printers on my network, Look further, and fields for a name, an address and an API key beside Test and Add printer](docs/img/readme-connect.jpg)

Find printers on my network looks for U1s on your home network, or you type an address. Test first: adding a printer
never starts a print. Another printer that runs Klipper with Moonraker adds the same way, and Deja Vu1 reads its size
and heads from the printer. Away from home, Settings › Phone & away shares the app on your private Tailscale network,
and the code on the Overview opens it on your phone.

### Find a project

![Files, Projects: one list of the sample projects with their source, colours and size, the five-colour MakerWorld sample chosen and its details in a pane at the right, and a question asking before Deja Vu1 reads the slicers' folders](docs/img/readme-files.jpg)

Files opens on Projects: your files and, after you say yes once, the recent projects of Snapmaker Orca, OrcaSlicer,
Bambu Studio, Creality Print, Elegoo Slicer, QIDI Studio, Flashforge Orca and PrusaSlicer on your computer, newest first,
with each project's plates, colours and heads, and the time and weight of one that was sliced. Open puts it on the
Slicer's plate. A project made for another printer is set up for the U1 as it opens, with a short list in words of
anything that did not carry over. Deja Vu1 only reads your slicers' folders. The Library sorts files into folders, and
Send to phone shows a QR code that lasts ten minutes and gives your phone one file.

### Slice

![The Slicer's Prepare page: the sample 3DBenchy on the U1's plate with the move arrows, the printer, four heads, the process settings and the object list in a dock at the left, the object's position and size at the right, and Slice plate at the bottom right](docs/img/readme-slicer.jpg)

The Slicer is laid out like Snapmaker Orca, on the U1's own plate. Put STL, 3MF, OBJ and STEP models on it, then drag,
turn, scale, arrange and orient them. Give each one a head from T0 to T3, or paint colours and supports onto it. Cut a
model with a plane you drag in the view, and add pins and sockets so the parts line up when you glue them. A project can
spread over several named plates.

Each of the 122 print settings has a short note beside it. Problems such as a model over the edge or a missing prime
tower come with a fix. After slicing, the Preview shows every layer coloured by line type, head, speed or object, with
each object's filament and cost and a view from underneath of the first layer. Deja Vu1 installs Snapmaker Orca for you,
apart from any copy you already have. Once a printer has three finished prints to compare, a sliced plate's time is
corrected by that printer's own history.

Slicing in OrcaSlicer 2.5 or newer? The plugin in [`orca-plugin/`](orca-plugin/README.md) docks your printers' state
and heads beside OrcaSlicer's plate and shows Confirm Print's verdict after each export. Other slicers can hand each
export to Deja Vu1 with the script in [`slicer-handoff/`](slicer-handoff/README.md).

### Print

![Confirm Print refusing the built-in unsafe example file: the printer is busy, it extrudes outside the 270 mm build volume on line 35, and T0 has orange loaded where the file wants red](docs/img/readme-confirm.jpg)

Confirm Print reads the file and the printer together: the build volume, heads and temperatures (with line numbers),
the colour loaded in each head, nozzles, spool weight, maintenance, time, grams and cost. The server checks again when
you press Start, from your phone too. What it finds is advice: a colour that differs from the file, a missed maintenance
date or a file meant for another nozzle shows with its reason, and **Print anyway** starts the print when you meant it.
Only what the printer itself refuses, such as a print already running, stops a start, and Deja Vu1 says why. Before a
filament change or a pause, the Printer page says roughly when it comes, and with notifications set up, your phone hears
about it ten minutes ahead. **Fit it to your day** shows when the file's colour changes, pauses and its end fall if it
starts now, and the earliest start that puts all of them in your waking hours; one press queues it to start by itself
then (Deja Vu1 has to be running at that time, on a computer or on the printer with its phone page on). While a print runs, Deja Vu1 holds the controls that could harm it and shows the reason
beside each one. If one part on a full plate fails, skip it and let the rest finish.

### Watch a print

![The Printer screen: the 3D twin of a U1 filling the window with each head, the bed and the chamber showing their temperature on the machine and T0 printing, a print card top left, the demo camera picture top right under Halt, and a column of labelled control buttons at the left](docs/img/readme-printer.jpg)

A model of the U1 follows the print: the head on the gantry, the bed dropping as layers build, the spools in their
colours and the print itself, drawn from the file's own G-code with supports and the prime tower. Press a head, a spool,
the bed or the chamber light for its readings and controls, and drag the layer slider to see the print after any earlier
layer. The camera window moves where you want it, and the G-code console can float as a small window pinned over every
screen.

**With your own AI.** Sign in to a Claude or ChatGPT plan from the app, or connect a model on your computer or an API key
from any of 29 services. Print watch looks at the camera every few minutes, rates what it sees, explains why and follows
your rule for each kind of problem (note it, alert you, pause, or let the AI decide). Ask in your own words: the assistant
reads the printer, files and history, makes and slices parts and writes automations. Fixed limits hold whatever it is
told, only your tap starts a print, and conversations stay on your computer. [AI assistant](docs/ai-assistant.md)

**It remembers.** A file that comes back says how often it printed and how the last time ended. Printer › Prints keeps
each print with its picture, time-lapse, real against estimated time and cost; Reprint runs the same G-code again, and
Replay plays an ended print back on the twin, layer by layer. Files are recognised by a fingerprint worked out on your
computer.

### Look after it

![Maintenance: Overdue, Due soon and OK counts beside print hours, prints and filament, seven tasks with their progress bars and Mark done buttons, and the error code lookup, the logbook and a nozzle swap form at the right](docs/img/readme-care.jpg)

Seven maintenance tasks count print hours, prints and days. Each head keeps its own tool-change count and the two
cleaning jobs Snapmaker's guide describes, and the twin marks a head that is due. The bed mesh is kept with its date and
explained in plain words. There are calibration helpers, a logbook of problems and fixes, and a filament inventory that
imports from Spoolman, reads the spool tag each head reports and warns when a roll runs low.

When the printer stops with an error code, Deja Vu1 shows Snapmaker's own explanation with the wiki's guide beside it.
The lookup knows all 413 codes in Snapmaker's table. [Error codes](docs/error-codes.md)

### Many printers

![All printers: three demo printer cards with their demo camera picture, progress, the spool in each head and temperatures, and the Add a printer pane docked at the right](docs/img/readme-printers.jpg)

Up to 12 printers on one screen, each with its picture, state, finish time, the spool in each head, temperatures and a
health score. Four or more start as a wall of pictures. **Needs you** on the Overview ranks what wants a person: a fault,
a paused or finished print, maintenance that is due. The print queue waits until you confirm the bed is clear, and the
Farm desk draws each printer's day as a lane. Screens with a list and its details put them side by side in panes you can size,
fold away and reset.

### Colour

![Files, Library: a five-colour MakerWorld Benchy in 3D beside its size and actions, and under them the four heads with the colour each will print and the spool loaded, a sentence that five colours share four heads, and each filament with the head it prints on](docs/img/readme-colour.jpg)

Projects with any number of colours fit the U1's four heads, with a sentence for each colour that shares a head. To keep
every colour instead, Files can split the plate into jobs of up to four colours, or save one print that pauses where a
spool has to be swapped by hand. Give a model the colour it should come out in and Match colours picks the head with the
closest filament. A colour checker that measures the loaded spool is in progress ([Coming next](#coming-next-deja-vu1-sense)).

### Your changes

Settings › Your changes sets up a folder next to your Deja Vu1 data. Start Claude Code, Codex, Cursor or any AI that
edits files in that folder and say what you want: an orange sidebar, Games hidden, a Preheat PLA button on Overview.
The folder carries a guide the AI reads first: it asks the AI to write only there and to leave Halt and Confirm Print's
checks alone. A saved change to the look shows within a few seconds; a change to how something works asks for a reload. There is no copy of the project to keep up to date, updates never touch the
folder, and nothing in it leaves your computer. A mistake shows as one message with a way to open the app without your
changes. See [Your changes](docs/your-changes.md).

### On the printer's own screen

Deja Vu1 can also run on the U1 itself, on its touchscreen, with four looks to pick from (Glass, Big buttons,
Workshop and Daylight), error codes explained in plain words with a QR code to the guide, the next filament change
counted down, and printing from the screen. The printer can serve the phone page too, so a phone is all you need.
Design looks of your own in Settings, Look: change the colours, layout, panels and corners while a picture drawn by
the screen's own code shows the result, then share the look as a small file or send it to the printer. It uses
Snapmaker's Root Access, needs no custom firmware, installs with one press from Settings (a window asks for the
printer's root password), and a restart brings Snapmaker's screen back. It has not yet run on a real U1. See
[On the printer's own screen](docs/on-printer.md).

**And the rest.** Ten languages: English, Spanish, German, French, Italian, Brazilian Portuguese, Simplified and Traditional Chinese, Japanese or Korean; Glass, Workbench or Control; light or dark; status
colours that also work for people who tell red and green apart with difficulty. Rules send ntfy, Discord or Telegram
notifications, set a WLED strip or Home Assistant (28 sensors), or pause a print.

<sub>Pictures from the built-in demo printers, in the default look. Remake them with `tools/readme-images/capture-readme.js` and `tools/readme-images/capture-features.js`.</sub>

## Try it without installing

The [online demo](https://deja-vu1.jmath1110.workers.dev/?demo) runs in your browser. It plays a recording of three demo U1s, and halfway through, a
filament jam shows up in Needs you. Click anything: nothing there reaches a printer. The
[product page](https://deja-vu1.jmath1110.workers.dev) shows what each screen does.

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
   Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/deja-vu1-update.zip' -OutFile "$env:TEMP\dejavu1.zip"
   Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force
   Set-Location $dest
   if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } else { python start.py --background }
   ```

**Mac or Linux:** open **Terminal** (Cmd + Space, type `Terminal`, press Enter), paste this block and press Enter:

```bash
curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/deja-vu1-update.zip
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
Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/deja-vu1-update.zip' -OutFile "$env:TEMP\dejavu1.zip"
Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force
Set-Location $dest
if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } else { python start.py --background }
```

Mac and Linux:

```bash
curl -s -o /dev/null -X POST -H 'Content-Type: application/json' -d '{"for_update":true}' http://localhost:8000/api/app/stop; sleep 2; pkill -f 'Deja_VU1/backend/app.py'
curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/deja-vu1-update.zip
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
if (-not (Test-Path "$dest\start.py")) { $ProgressPreference = 'SilentlyContinue'; Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/deja-vu1-update.zip' -OutFile "$env:TEMP\dejavu1.zip"; Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force }
Set-Location $dest
if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } elseif (Get-Command python -ErrorAction SilentlyContinue) { python start.py --background } else { Write-Host 'Deja Vu1 needs Python 3.8 or newer: https://www.python.org/downloads/' }
```

Mac and Linux:

```bash
[ -f ~/Documents/Deja_VU1/start.py ] || { curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/deja-vu1-update.zip && python3 -m zipfile -e /tmp/dejavu1.zip ~/Documents/Deja_VU1 && chmod +x ~/Documents/Deja_VU1/*.command ~/Documents/Deja_VU1/*.sh; }
cd ~/Documents/Deja_VU1 && python3 start.py --background
```

</details>

## Safe by design

- **No invented numbers.** With no printer connected and demo data off, the server answers
  `{"connected": false, "demo": false}` and every panel shows an empty state. Demo data is
  labelled on every panel, and it never reaches a real printer.
- **Honest controls.** A command the printer refuses shows as refused, in words.
- **An assistant on a short lead.** The AI asks for named steps and Deja Vu1 checks each one: heater
  limits, the printer's own size, no moves before homing, the nozzle kept 2 mm off the bed. It can
  open Confirm Print and cannot press Start.
- **Watch-only mode** makes the server refuse every command to a real printer. Reads, the camera
  and Halt (the stop button) still go through.
- **You choose who can use it.** There's no login. Settings, Security lets in any device on your
  network (the default), this computer and paired devices, or only this computer. It answers only
  to local addresses (which stops DNS rebinding), refuses commands sent by other websites, can't be
  framed and runs scripts only from its own files. Settings, Security also lists what other devices
  asked for lately. Away from home, use Tailscale or a Cloudflare Tunnel behind Cloudflare Access.
  [How it is protected, and what is not](docs/security.md) · [Reporting a problem](SECURITY.md) ·
  [Remote access](docs/remote-access.md)
- **Your data stays on your computer**, in `backend/data/`, as plain JSON and files. Updates never
  touch it.

## What leaves this computer

Deja Vu1 sends no usage counts, no analytics and no crash reports, and it needs no account. A connection
to the internet starts with something you did: pressing Check for updates, installing the slicing engine,
opening an error code's guide, connecting an AI, adding an alert service or pasting a model link.
Everything else stays on your computer or on your own network. The full list, with what each
connection sends and how to stop it, is in Settings under Help and in
[What leaves this computer](docs/privacy.md). A test fails when the code can reach an address that list
does not name.

## What has been tested

- **On a real U1** (stock firmware 2.1.2, run of 22 November 2026, checked against the printer's own
  readings and the camera): live readings and the 3D twin, slicing on Windows, a two-colour print that
  ran to the end through Confirm Print, pause, resume, speed, skipping one object, cancel, Halt (the
  printer in shutdown within 0.2 s) and Restart firmware, Watch-only mode, the camera and time-lapses,
  the Printer page controls and the AI assistant. The assistant has also run through a paid API key.
  Not yet run there: a link that drops mid-move, two browser tabs at once, a real notification send,
  Backup restore and an update install.
- **Automated:** 3732 tests passed on Python 3.13 (Later on 16 December 2026 the 84 new tests (the printer's own screen, Print anyway, looks of your own, the one-press install, Fit it to your day, the safer install, printer messages without a code and the phone-only install) passed, and a full run in a sandbox with no working browser passed every test except the browser checks, which could not start Chromium there; those browser checks last ran earlier that day. The 3648 tests before them passed on 16 December 2026: one run split into three parts at the same time, the slowest part 1,801 seconds, 8 skipped. One test failed in that run: a browser check of the online demo's folders, because the demo's new welcome panel covered the button it presses; the welcome now stays out of automated browsers and the check passed when run again. Every run, each failure and what was done about it: [What has been tested](docs/testing.md).) GitHub Actions
  runs them on Python 3.8, 3.10, 3.12 and 3.13, and again before every release.
- **Projects from other slicers:** the list, Open and the conversion of a sample project from each source run in the
  suite and in a browser against stand-in slicer folders. Not yet run: a real install of each slicer, the Windows and
  macOS ways of starting a program, and opening a converted project in Snapmaker Orca itself.
- **More colours than heads:** the job and hand-swap plans, the saved copies and the pauses in the sliced G-code run in
  the suite, and the Files section in a browser, with test projects. Not yet tried: changing a spool during one of these
  pauses on a real U1.
- **Pins for cut parts:** the pin and socket shapes, both parts staying closed and their volumes run in the suite, and cutting
  with pins, dragging the cut plane and a project's settings coming back run in a browser with a stand-in engine. Not yet
  tried: a pinned cut sliced by the real engine, and how printed pins fit.
- **Slicing engines run for real:** Snapmaker_Orca 02.08.01.55 and OrcaSlicer 2.4.2 on Linux, and
  Snapmaker Orca v2.4.1 on Linux and Windows.
  Other builds slice too, and the Slicer's engine card lists the builds with recorded runs.
- **With stand-ins in the suite:** macOS and Windows start-up, a second printer and other Klipper
  printers, the Extended Firmware's camera, Spoolman, WLED, Home Assistant, Tailscale and error codes
  raised the way the U1's firmware raises them. Each stand-in answers the way the real program does.
- **Error codes:** the code reading follows the firmware's published source and the stand-in. A real
  U1 raised its dirty-bed pause and its Halt shutdown on 22 November and the Logbook recorded both;
  a tester can confirm the rest by comparing the app with the printer's screen.

The dated record, with the hardware still in progress: [docs/testing.md](docs/testing.md).

## Coming next: Deja Vu1 Sense

Four heads mean four chances to load the wrong spool. Confirm Print already compares the colour each head was sliced for with the colour the printer reports, and refuses a known mismatch. A spool the printer can't identify reports no colour, so the next step is a small sensor that reads the filament itself.

**With it on, the app shows:**

- On the Filament screen, what the sensor sees on each head in words ("Looks dark orange") and whether the printer reports the same colour.
- In Confirm Print, the sensor's reading beside the file's colour and the printer's report. It asks you to look at the spool when they disagree and never blocks a start.
- On the Printer screen, the same line on a spool's card.
- One press, **Use this colour for a new spool**, fills the new spool form with the measured colour. Nothing goes to the printer.

**What you build:** a Waveshare AS7341 sensor in a printed black block, and a Raspberry Pi Pico W on a USB charger beside it. The Pico sends readings over your home Wi-Fi or a USB cable. A setup window walks you through seven steps and ticks each one. The design also covers the TCS34725 sensor and a four-sensor board for later.

**Where it stands:** everything is tested with stand-ins. The firmware has not run on a real Pico W, the holder has not been printed and no spool has been measured, so there is no accuracy figure. Spool scales come after it. [The guide](docs/colour-checker.md), [the companion API](docs/colour-sensor-api.md), [the design](docs/hardware-modules.md).

## Questions

**Is it free?** Yes, and open source under the MIT licence. There is nothing to buy and no account to make.

**Do I need to install anything on the printer?** No. Deja Vu1 talks to Moonraker, which every U1 already runs. It works
with stock firmware.

**Does it replace Snapmaker Orca?** It can slice on its own with the Snapmaker Orca engine, which it installs for you.
If you would rather keep slicing in Orca, open your projects from Files and let Confirm Print check the result, or use
the OrcaSlicer plugin in [`orca-plugin/`](orca-plugin/README.md).

**Does it work with other printers?** Any Klipper printer with Moonraker adds the same way, and Deja Vu1 reads its size
and heads from the printer. The plate, the twin and the checks are made for the U1.

**What leaves my computer?** Nothing by itself. Updates, the slicing engine, an AI or an alert service connect only after
you set them up. [What leaves this computer](docs/privacy.md) lists every connection.

**Can it break my printer?** It sends ordinary Klipper commands through Moonraker, as a web interface such as Fluidd does, and checks them first:
heater limits, the printer's size, no moves before homing. Watch-only mode makes it send nothing at all. Keep an eye on
your first prints, as you would with any new tool. [Terms of use](docs/terms.md)

**Who made it?** One maker, writing with an AI coding assistant, with help from U1 owners who test it on their printers.
[CREDITS.md](CREDITS.md) names everything it builds on.

## How it's built

- Python's standard library and nothing else: no packages to install. A hand-written WebSocket
  carries live state to every open page.
- Plain HTML, CSS and JavaScript: no framework, no build step. The 3D views use WebGL directly.
  The fonts ship with the app; nothing loads from a CDN, and there are no analytics.
- Deja Vu1 is its own code under the MIT licence. It talks to Moonraker and Klipper through their
  public API and slices with an engine you install. Facts about file formats and the U1 come from
  reading those projects' source; no code is copied. [CREDITS.md](CREDITS.md) lists each project
  and its licence.
- Deja Vu1 is written with the help of an AI coding assistant,
  [Claude Code](https://claude.com/claude-code), and every change is in the public history.

![By the numbers: 3732 automated tests, a 250 ms server loop target, 12 printers on one dashboard, 0 packages to install beyond Python, 7 maintenance tasks, 28 Home Assistant sensors, 27 printers in the farm sandbox, and the 270 mm per axis U1 build volume its files are checked against](docs/img/explainer-by-the-numbers.jpg)

## Documentation

| For | Read |
|---|---|
| Installing and first steps | [Getting started](docs/getting-started.md) |
| Adding a real printer, and what each message means | [Connecting a real printer](docs/real-printer.md) |
| What can leave your computer, and how to stop each one | [What leaves this computer](docs/privacy.md) |
| Who can reach Deja Vu1, what protects it, what does not, and what was checked | [Security](docs/security.md), [reporting a problem](SECURITY.md) |
| What an error code means, and where the words come from | [Error codes](docs/error-codes.md) |
| Deja Vu1 in nine languages besides English (first, AI-made translations), and how a round of translation runs | [Translating Deja Vu1](docs/translating.md) |
| Trying Deja Vu1 on your own U1 | [Try it on your U1](docs/first-connection.md), [test it and send a report](docs/beta-testing.md) |
| What ran where, with dates | [What has been tested](docs/testing.md) |
| Reviewing it: ten minutes without a printer, what is new since Phase 1, what is not done | [Check Deja Vu1 yourself](docs/for-reviewers.md) |
| How it works, where each figure comes from and how it fails safely, in four pages | [Technical overview](docs/technical-overview.md) |
| Slicing, plates and engines | [Slicing and models](docs/slicing-and-models.md), [engine support](docs/engine-support.md) |
| Reaching it away from home | [Remote access](docs/remote-access.md), [low-latency camera](docs/low-latency-camera.md), [AR preview](docs/ar-preview.md) |
| The AI assistant: connecting, limits, what was tested | [AI assistant](docs/ai-assistant.md) |
| Changing how Deja Vu1 looks and works with your own AI | [Your changes](docs/your-changes.md) |
| Deja Vu1 on the U1's own touchscreen, and the phone page served by the printer | [On the printer's own screen](docs/on-printer.md) |
| Keeping a copy of your data | [Backup and recovery](docs/backup-and-recovery.md) |
| The hardware modules | [Hardware modules](docs/hardware-modules.md) |
| How the code fits together | [Architecture](docs/architecture.md), [releasing](docs/releasing.md) |
| Every version | [CHANGELOG.md](CHANGELOG.md) |

## For developers

```bash
git clone https://github.com/Jbyjre/Deja_VU1.git
cd Deja_VU1
python3 start.py          # opens http://localhost:8000
```

Run the tests with `python3 -m unittest discover tests` (about 11 to 15 minutes; they use simulated
printers and a temporary data folder). `node tools/browser-walk.js` opens every screen and the main
workflows in a real browser (it needs Node, Playwright for Node and a Chromium; `--axe` adds an
accessibility check), and `python3 tools/stand-in-printer.py` runs a pretend printer to try the
dashboard against. Every change also shows in the online demo, which is the
same `frontend/` folder playing back a recording: a new or changed route needs
`python3 tools/online-demo/record.py`. Every merge to `main` publishes a release, and the pull
request title becomes its note. [CONTRIBUTING.md](CONTRIBUTING.md) has the house rules and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) how people treat each other here;
[CLAUDE.md](CLAUDE.md) and `.claude/rules/` are the working notes for AI coding sessions.

Settings for one start, as environment variables: `PORT` (default 8000), `DEJAVU_DATA_DIR`
(default `backend/data/`), `DEJAVU_ALLOWED_HOSTS` (extra host names, such as a tunnel's domain),
`DEJAVU_WATCH_ONLY=1`, `DEJAVU_MOONRAKER_LOG=1` (print every exchange with a printer),
`DEJAVU_SLICER_PATH`, `DEJAVU_WINDOW=browser|window|none` and `DEJAVU_NO_BROWSER=1`.

## Credits and licence

Deja Vu1 is MIT licensed: see [LICENSE](LICENSE). The OrcaSlicer plugin in `orca-plugin/` runs inside OrcaSlicer and
carries OrcaSlicer's licence, the GNU AGPL 3.0, for that folder alone ([orca-plugin/LICENSE](orca-plugin/LICENSE)).

It talks to Moonraker and Klipper, slices with Snapmaker Orca or OrcaSlicer, reads the camera of the community Extended
Firmware and quotes Snapmaker's error code table. [CREDITS.md](CREDITS.md) lists each project, what Deja Vu1 does with
it and its licence. [Terms of use](docs/terms.md) covers the rest: no warranty, your own accounts with AI and alert
services, and the names Snapmaker and U1.

Snapmaker and U1 are trademarks of Snapmaker. Deja Vu1 is an independent project, not made or endorsed by Snapmaker.
