# Deja Vu1

A free dashboard for Snapmaker U1 3D printers. See every U1 on one screen, check a print before
it starts, slice and inspect plates, and keep each printer maintained. It runs on your own
computer, and you open it in a browser tab, in its own window or on your phone. No account, no
cloud.

**[Try the online demo](https://deja-vu1.jmath1110.workers.dev/?demo)** ·
[Install](#install) · [What has been tested](docs/testing.md) ·
[Getting started](docs/getting-started.md) · [Changelog](CHANGELOG.md)

![Deja Vu1: Your U1s. One workspace. Printer cards from the actual app with the built-in demo printers, over conceptual blue loop artwork. Free, tested on a real U1](frontend/img/social-card.png)

<sub>App cards from the built-in demo printers. The blue loop is AI-generated brand art, not
hardware or a print. Deja Vu1 is an independent project, not made or endorsed by Snapmaker.</sub>

**Tested on a real Snapmaker U1** with stock firmware 2.1.2: live readings and the 3D twin, a
two-colour plate sliced in the app and printed to the end through Confirm Print, pause, resume,
skipping an object, cancel, Halt, the camera and time-lapses, and the Printer page controls. Snapmaker sponsored the printer through its Innovation Fund. Every merge publishes a
new version on the [releases page](https://github.com/Jbyjre/Deja_VU1/releases/latest), and the
app updates itself from there.

![The Deja Vu1 Overview: the selected printer's camera showing the whole picture, with its state, progress, time left and readings under it, a Needs you list ranking a dock error, a paused print and overdue maintenance across three demo printers, and every printer in a list at the side](docs/img/readme-overview.jpg)

<sub>The Overview with the built-in demo printers. **Needs you** puts a dock error, a paused print
and overdue maintenance at the top.</sub>

## What stands out

| | Where it lives |
|---|---|
| A full slicer on the U1's own plate, laid out like Snapmaker Orca, with the engine installed for you | [Slice](#slice) |
| A live 3D twin of the U1 that moves as the real one does and draws your print's own layers; press a head, a spool or the bed to control it | [Watch a print](#watch-a-print) |
| Confirm Print reads the file and the printer together and refuses in words when something is wrong | [Print](#print) |
| Every project from the slicers on your computer in one list, with Bambu, Prusa and MakerWorld projects set up for the U1 as they open | [Find a project](#find-a-project) |
| An AI print watch, with your own AI, that decides what a problem deserves (a note, an alert, a pause) and says why | [Watch a print](#watch-a-print) |
| Care counted per head: tool changes, a guided bed mesh check, calibration helpers and error codes in Snapmaker's words | [Look after it](#look-after-it) |
| Many U1s on one screen, with Confirm Print on every start | [Many printers](#many-printers) |
| Change how it looks and works by asking your own AI, in a folder on your computer that every update leaves alone | [Your changes](#your-changes) |
| Nothing leaves your computer: no account, no usage counts, every connection listed | [What leaves this computer](#what-leaves-this-computer) |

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

A screen laid out like Snapmaker Orca, on the U1's own plate. Put STL, 3MF, OBJ and STEP models on it; drag, turn, scale, lay
on a face, arrange and orient them; give each a head T0 to T3 or paint colours and supports onto it; cut a model with a
plane you can drag in the view, with pins on one part and sockets in the other so the parts line up when you glue them;
spread a project over several named plates. Change any of 122 print settings with a plain-words note beside each, see
problems (over the edge, a missing prime tower, overhangs) with a fix for each, slice, then check every layer in a
Preview coloured by line type, head, speed or object, with each object's filament and cost and a view from underneath
that shows the first layer on the bed. Deja Vu1 can install Snapmaker Orca for you, kept apart from any copy you
have. A sliced plate shows its estimated cost and, once the printer has three finished prints to compare, its time
corrected by that printer's own history. The plate a G-code is sliced from keeps its settings, so opening that project
again from Prints offers them back.

Slicing in OrcaSlicer 2.5 or newer? The plugin in [`orca-plugin/`](orca-plugin/README.md) docks your printers' state
and heads beside OrcaSlicer's plate and shows Confirm Print's verdict after each export. Other slicers can hand each
export to Deja Vu1 with the script in [`slicer-handoff/`](slicer-handoff/README.md).

### Print

![Confirm Print refusing the built-in unsafe example file: the printer is busy, it extrudes outside the 270 mm build volume on line 35, and T0 has orange loaded where the file wants red](docs/img/readme-confirm.jpg)

Confirm Print reads the file and the printer together: the build volume, toolheads and temperatures (with line
numbers), the colour loaded in each head, nozzles, spool weight, maintenance, time, grams and cost. The server checks
again when you press Start, even from your phone, and refuses in words if something changed. While a print runs, the
controls that could harm it are held, each with its reason beside it. Skip one failed object and let the rest finish.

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

Seven maintenance tasks counted by print hours, print counts and the calendar, each head's tool changes and the two
cleaning jobs Snapmaker's guide describes (marked on the twin when due), the bed mesh kept with its date, read in words
and measured for you, calibration helpers, a logbook of problems and fixes, and a filament inventory with Spoolman
import, the spool tag each head reports and a warning when a roll runs low. The bed suggestion and Confirm Print quote
Snapmaker's glue and temperature tables for the plate you set, and warn when a file was sliced for another plate. When the printer stops with a code, Deja Vu1 shows what it means in Snapmaker's own words with the wiki's guide
beside it; the lookup finds any of the 413 codes in Snapmaker's table. [Error codes](docs/error-codes.md)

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

**And the rest.** Ten languages: English, Spanish, German, French, Italian, Brazilian Portuguese, Simplified and Traditional Chinese, Japanese or Korean; Glass, Workbench or Control; light or dark; status
colours that also work for people who tell red and green apart with difficulty. Rules send ntfy, Discord or Telegram
notifications, set a WLED strip or Home Assistant (28 sensors), or pause a print.

<sub>Pictures from the built-in demo printers, in the default look. Remake them with `tools/readme-images/capture-readme.js` and `tools/readme-images/capture-features.js`.</sub>

## Try it without installing

The [online demo](https://deja-vu1.jmath1110.workers.dev/?demo) runs in your browser and plays a
recording of three simulated printers; halfway through, a filament jam reaches Needs you. It
never connects to a printer. The [product page](https://deja-vu1.jmath1110.workers.dev) has the
75-second film.

## Install

Deja Vu1 needs Python 3.8 or newer. Copy the block for your computer, paste it and press Enter. It
downloads the newest release into your Documents folder and starts it in under a minute. Run the
same block again any time to repair the app; your settings and files stay put.

### Windows: paste into PowerShell

1. Open **PowerShell**: press the Windows key, type `PowerShell`, press Enter.
2. **No Python yet?** Paste this line first, wait for it to finish, then close PowerShell and open
   it again:

   ```powershell
   winget install -e --id Python.Python.3.12
   ```

3. Paste this block and press Enter:

   ```powershell
   $ProgressPreference = 'SilentlyContinue'
   $dest = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Deja_VU1'
   Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/deja-vu1-update.zip' -OutFile "$env:TEMP\dejavu1.zip"
   Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force
   Set-Location $dest
   if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } else { python start.py --background }
   ```

You can close PowerShell afterwards. Deja Vu1 stops by itself once no page has been open for 5 minutes
and nothing is under way, so no Python is left running; open the dashboard again and press **Start**.
[How Deja Vu1 runs](docs/how-it-runs.md) says what it runs on, what runs and when, and what it needs from your computer.

### Mac or Linux: paste into Terminal

Open **Terminal** (Cmd + Space, type `Terminal`, press Enter), paste this block and press Enter:

```bash
curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/deja-vu1-update.zip
python3 -m zipfile -e /tmp/dejavu1.zip ~/Documents/Deja_VU1 && chmod +x ~/Documents/Deja_VU1/*.command ~/Documents/Deja_VU1/*.sh
cd ~/Documents/Deja_VU1 && python3 start.py --background

```

If your Mac asks to install the command line developer tools, click **Install**, wait, then paste
the block again. The same block works on Linux and a Raspberry Pi.

### No code

Download **deja-vu1-update.zip** from the
[newest release](https://github.com/Jbyjre/Deja_VU1/releases/latest), extract it into Documents
and double-click `start-windows.bat` or `start-mac.command`. Or clone
`https://github.com/Jbyjre/Deja_VU1` with GitHub Desktop. Either way you need Python from
[python.org](https://www.python.org/downloads/) first (on Windows, tick **Add python.exe to
PATH**). [Getting started](docs/getting-started.md) walks through every step.

### Connect your printer

**Printers → Add a printer → Find printers on my network**, or type the printer's IP address and
press **Test**. Nothing gets installed on the printer: Deja Vu1 talks to Moonraker, the service
every U1 already runs. Turn on **Settings › Printers & connection › Watch-only mode** first if you want to look around
before Deja Vu1 can send the printer anything. [Connecting a real printer](docs/real-printer.md)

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
- **Automated:** 3621 tests passed on Python 3.13 (14 December 2026: one run split into three parts at the same time, the slowest part 1,876 seconds, 8 skipped. Four tests failed in that run: the test count quoted in these documents was still the old one, and was updated; two browser checks (the colour checker's setup and the Slicer step of the walk through every screen) failed while the three parts loaded the computer and passed when run again on their own. Every run, each failure and what was done about it: [What has been tested](docs/testing.md).) GitHub Actions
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

![By the numbers: 3621 automated tests, a 250 ms server loop target, 12 printers on one dashboard, 0 packages to install beyond Python, 7 maintenance tasks, 28 Home Assistant sensors, 27 printers in the farm sandbox, and the 270 mm per axis U1 build volume its files are checked against](docs/img/explainer-by-the-numbers.jpg)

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

## License

MIT. See [LICENSE](LICENSE). The OrcaSlicer plugin in `orca-plugin/` runs inside OrcaSlicer and carries OrcaSlicer's
licence, the GNU AGPL 3.0, for that folder alone ([orca-plugin/LICENSE](orca-plugin/LICENSE)).
