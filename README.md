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

## What you can do

- **See every printer at once.** State, progress and finish time, the filament in each of the four
  heads, temperatures and a health score, for up to 12 printers. **Needs you** ranks what wants a
  person: a fault, a paused or finished print, maintenance that's due.
- **Ask an assistant, with your own AI.** Sign in to a Claude or ChatGPT plan from the app, or connect
  a model on your computer or an API key from any of 29 services. Print watch looks at the camera
  every few minutes, rates what it sees, explains why and follows your rule for each kind of
  problem (note it, alert you, pause, or let the AI decide), and you can try it first on a recorded
  time-lapse; print doctor reads a photo of a bad print. Ask in
  your own words: it reads the printer, files and history, homes, moves and heats by itself, makes and
  slices parts, writes automations, and asks only before it ends a print early. Each part it makes
  keeps every version with a 3D view, its weight and a check that the shell is closed, and it can
  lay out the Slicer's plate and settings as a plan you run with one press. Fixed limits hold
  whatever it is told, only your tap starts a print, and conversations stay on your computer.
  [AI assistant](docs/ai-assistant.md)
- **Check a print before it starts.** Confirm Print reads the file and the printer together: the
  build volume, toolheads and temperatures (with line numbers), the colour loaded in each head,
  nozzles, spool weight, maintenance, time, grams and cost. The server checks again when you press
  Start, even from your phone, and refuses in words if something changed.
- **It remembers what you printed.** A file that comes back to Files, Confirm Print or the Slicer says how
  often it printed and how the last time ended, with the layer it stopped at and what the AI watch noted. Print it
  like the time it worked runs the same G-code again, and Confirm Print says which heads hold other filament now.
  Printer › Prints shows plain facts from your own prints, such as how often PETG finished, each with the prints behind it.
  Replay plays an ended print back on the 3D twin, layer by layer, with its temperatures, its time-lapse frames and the
  AI watch's notes on one line you can scrub, and a button that jumps to where it went wrong.
  Files are recognised by a fingerprint worked out on your computer; nothing is sent anywhere.
- **Watch a live 3D twin.** A model of the U1 follows the print: the head on the gantry, the bed
  dropping as layers build, the spools in their colours, and the print itself, drawn from the
  file's own G-code, supports and prime tower included. Press a head, a spool, the bed or the chamber light
  for its readings and controls, and drag the layer slider to see the print as it stood after any earlier layer.
  A line under the picture says where it comes from and how old the reading is. One click turns it into an
  engineering drawing with dimensions.
- **Slicer.** A screen laid out like Snapmaker Orca, on the U1's own plate: put STL, 3MF and OBJ models on it,
  drag, turn, scale, lay on a face, arrange and orient them, give each model a head T0 to T3, set the four
  heads' layer heights, change any of 118 print settings with a plain-words note beside each, see problems
  (over the edge, a missing prime tower, overhangs) with a fix for each, slice, then check every layer in a
  Preview coloured by line type, head or speed before you press Print. Deja Vu1 can install Snapmaker Orca for
  you, kept apart from any copy you have, and does the slicing with it. A sliced plate shows its estimated cost
  (filament and electricity from the prices you keep in Print cost) and, once the printer has three finished prints
  to compare, its time corrected by how that printer's own prints ran against their estimates. A bed temperature
  outside the range Snapmaker's guide gives for that material on the textured PEI plate is flagged before you slice.
  With more than one printer, Print on another U1 sends the sliced plate to that printer's Confirm Print.
Projects from Bambu Studio, PrusaSlicer, OrcaSlicer and its forks, MakerWorld and Printables
  convert to the U1, with any number of colours fitted to its four heads.
- **Open a project from any slicer.** Files opens on Projects: your files and, after you say yes once, the recent
  projects of Snapmaker Orca, OrcaSlicer, Bambu Studio, Creality Print, Elegoo Slicer, QIDI Studio, Flashforge Orca and
  PrusaSlicer on your computer, newest first, with each project's plates, colours and heads, and the time and weight of
  one that was sliced. Open puts it on the Slicer's plate. One made for another printer is set up for the U1 as it
  opens, with a short list in words of anything that did not carry over, and one you saved again in its slicer shows as
  changed. Deja Vu1 only reads your slicers' folders.
- **Sort the library into folders.** Files, Library has a folder bar: All files, each folder you make and No folder.
  A file goes into a folder from its own panel, a folder can be renamed or deleted (its files stay in the library),
  and search covers every folder. The files on disk keep their names and places.
- **Send a file to your phone.** Send to phone on a library file or a kept time-lapse shows a QR code that lasts ten
  minutes. Your phone's camera opens it and the phone saves that one file. Only the computer running Deja Vu1 can make
  a link, and Stop sharing ends it at once.
- **Run the printer from your desk.** Move, heat, extrude and tune; fans, lights, the bed mesh (kept with its date,
  read in words, compared with the last one and measured for you), macros and the console, on one page per printer. While a print runs, the controls that could harm it are held, each with its reason beside it, and the nozzle is kept off the bed. The bed suggestion comes from Snapmaker's published temperature ranges for the textured PEI plate. Skip one failed object and let the rest finish.
- **Keep up with care.** Seven maintenance tasks counted by print hours, print counts and the
  calendar, each head's tool changes and the two cleaning jobs Snapmaker's guide describes (marked on the 3D twin
  when due, ranked across your printers), a logbook of problems and fixes, a filament inventory with Spoolman import, and a print
  queue that waits until you confirm the bed is clear.
- **Know what an error code means.** When the printer pauses or stops with a code, Deja Vu1 reads it
  and shows what it means in Snapmaker's own words, with the wiki's guide and videos beside it. A lookup
  finds any of the 413 codes in Snapmaker's table, by number or by words, and the logbook records each
  one with what was printing. [Error codes](docs/error-codes.md)
- **Check from your phone.** Scan the code on the Overview to open Deja Vu1 on your phone. Away
  from home, Settings → Away from home shares it on your private Tailscale network.
- **Automate the rest.** Rules send ntfy, Discord or Telegram notifications, set a WLED strip or
  Home Assistant (28 sensors), or pause a print.

<table>
<tr>
<td width="50%" valign="top"><img src="docs/img/readme-printer.jpg" alt="The Printer screen: the 3D twin of a U1 filling the window with each head, the bed and the chamber showing their temperature on the machine and T0 printing, a print card top left, the demo camera picture top right under Halt, and a column of labelled control buttons at the left"><br><sub><b>The Printer screen:</b> the live 3D twin is the room. Temperatures sit on the heads, the bed and the chamber; the print, the camera and every control are over it, one press away.</sub></td>
<td width="50%" valign="top"><img src="docs/img/readme-confirm.jpg" alt="Confirm print refusing the built-in unsafe example file: the printer is busy, it extrudes outside the 270 mm build volume on line 35, and T0 has orange loaded where the file wants red"><br><sub><b>Confirm Print, refusing:</b> every reason in words, and Start stays off.</sub></td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/img/readme-gcode.jpg" alt="The G-code preview of the two-colour Benchy sample: 240 layers, coloured by toolhead, with time, filament and a clear pre-flight"><br><sub><b>Inspect the G-code:</b> layers, heads and the pre-flight result before you print.</sub></td>
<td width="50%" valign="top"><img src="docs/img/readme-phone.jpg" alt="Deja Vu1 on a phone: the Printer screen with the printer in 3D, Halt and Pause at the top, a row of control buttons under the printer, and the running print and camera below" width="260"><br><sub><b>On a phone:</b> the printer first, with Halt and Pause in reach of your thumb.</sub></td>
</tr>
</table>

<sub>Pictures from the built-in demo printers, in the default look.</sub>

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
every U1 already runs. Turn on **Settings → Watch-only mode** first if you want to look around
before Deja Vu1 can send the printer anything. [Connecting a real printer](docs/real-printer.md)

<a id="update"></a>

<details>
<summary><b>Update in one paste</b></summary>

Updates install from **Settings → Version & updates**, and it's safe while a print runs: the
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
- **Automated:** 3378 tests passed on Python 3.13 (12 December 2026: one run of 3,378 tests, split into three parts that ran at the same time, took 1,319 seconds for the slowest part, with 8 skipped and four failures, all dealt with: the quoted test count (updated); two browser checks (`tools/linkorb-check.js` and `tools/colour-setup-check.js`) that read a card while a sensor or printer reading was redrawing it on a busy computer (each now reads and acts in one step, and both passed on their own); and the French spacing test, which found twelve French sentences with a plain space inside « » (now no-break spaces) and one with a colon where the English has a comma (rewritten); the French, German, Spanish and Chinese files were checked again afterwards. The four failed modules were run again after the fixes and passed; the whole suite was not run a second time. The run before it, on 3,349 tests, was one serial run of 3,090 seconds, with 7 skipped and four failures, all dealt with: the quoted test count (updated); one sensor calibration test that still expected the old wording of a refused white reference (the message now names the cause in plain words, so the test follows it; the 222 tests that touch the colour checker passed afterwards); and two tests of the Slicer's browser check, which stopped on one step, saving a named set, while other browsers were running on the same computer (the step now waits for each thing it needs, and the check then passed on its own, 104 of 104, with the same other work running). The whole suite was not run a second time. The run before it, on 3,313 tests, took 3,041 seconds, with 7 skipped and none failed. The run before it, on 3,265 tests, took 3,060 seconds, with 7 skipped and three failed: the quoted test count (updated) and two tests of the 3D twin touch browser check (`tools/twin-touch-check.js`), which press a head's tag and type a target on demo data and fail now and then: on the code before this release it failed in 3 of 8 alternating runs and on this release's code in 0 of 8 (4 of 20 runs in all on this release's code, 3 of 18 before it), so the cause is the check's timing and not this release. The run before it, on 3,214 tests, took 2,969 seconds, with 7 skipped and two failed. Both failures were the Console's browser check, on one step: after a page reload its input box is enabled before the printer's first reading arrives, and the command suggestions come with that reading, so keys typed in that gap showed no list. The check waits for the box and types again until the list shows (it passed 4 runs on its own and its test passed); the whole suite was not run a second time. The run before it, on 3,116 tests, took 2,856 seconds, with 7 skipped and four failed, all dealt with: the quoted test count, the Console's macro buttons held during a print, and one Safe controls step that read its lock line too early. The run before that, on 3,021 tests, took 2,872 seconds, with 7 skipped and one failed. The failure was the 3D twin touch browser check, which read where a head's tag was and what covered it in two separate steps while heads move; it reads both in one step now, and it passed in 16 later runs, 4 of them on the code before this release. The run before it, on the same count, found a tool palette that covered a button on the Printer screen (fixed) and two Slicer browser checks that fail on one step, saving a named set, when the computer is busy and pass on their own, see docs/testing.md). GitHub Actions
  runs them on Python 3.8, 3.10, 3.12 and 3.13, and again before every release.
- **Projects from other slicers:** the list, Open and the conversion of a sample project from each source run in the
  suite and in a browser against stand-in slicer folders. Not yet run: a real install of each slicer, the Windows and
  macOS ways of starting a program, and opening a converted project in Snapmaker Orca itself.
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

![By the numbers: 3378 automated tests, a 250 ms server loop target, 12 printers on one dashboard, 0 packages to install beyond Python, 7 maintenance tasks, 28 Home Assistant sensors, 27 printers in the farm sandbox, and the 270 mm per axis U1 build volume its files are checked against](docs/img/explainer-by-the-numbers.jpg)

## Documentation

| For | Read |
|---|---|
| Installing and first steps | [Getting started](docs/getting-started.md) |
| Adding a real printer, and what each message means | [Connecting a real printer](docs/real-printer.md) |
| What can leave your computer, and how to stop each one | [What leaves this computer](docs/privacy.md) |
| Who can reach Deja Vu1, what protects it, what does not, and what was checked | [Security](docs/security.md), [reporting a problem](SECURITY.md) |
| What an error code means, and where the words come from | [Error codes](docs/error-codes.md) |
| Deja Vu1 in Spanish, German, French and Simplified Chinese (first, AI-made translations), and how a round of translation runs | [Translating Deja Vu1](docs/translating.md) |
| Trying Deja Vu1 on your own U1 | [Try it on your U1](docs/first-connection.md), [test it and send a report](docs/beta-testing.md) |
| What ran where, with dates | [What has been tested](docs/testing.md) |
| Reviewing it: ten minutes without a printer, what is new since Phase 1, what is not done | [Check Deja Vu1 yourself](docs/for-reviewers.md) |
| Slicing, plates and engines | [Slicing and models](docs/slicing-and-models.md), [engine support](docs/engine-support.md) |
| Reaching it away from home | [Remote access](docs/remote-access.md), [low-latency camera](docs/low-latency-camera.md), [AR preview](docs/ar-preview.md) |
| The AI assistant: connecting, limits, what was tested | [AI assistant](docs/ai-assistant.md) |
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
request title becomes its note. [CONTRIBUTING.md](CONTRIBUTING.md) has the house rules;
[CLAUDE.md](CLAUDE.md) and `.claude/rules/` are the working notes for AI coding sessions.

Settings for one start, as environment variables: `PORT` (default 8000), `DEJAVU_DATA_DIR`
(default `backend/data/`), `DEJAVU_ALLOWED_HOSTS` (extra host names, such as a tunnel's domain),
`DEJAVU_WATCH_ONLY=1`, `DEJAVU_MOONRAKER_LOG=1` (print every exchange with a printer),
`DEJAVU_SLICER_PATH`, `DEJAVU_WINDOW=browser|window|none` and `DEJAVU_NO_BROWSER=1`.

## License

MIT. See [LICENSE](LICENSE).
