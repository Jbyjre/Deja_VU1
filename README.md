# Deja Vu1

![Your own AI, a new screen and a colour checker for your U1. Three photos from a real Snapmaker U1: Deja Vu1's screen on the printer, a loose strand the AI found on a print, and the colour checker going on the side](docs/img/marketing/hero.jpg)

**Deja Vu1 gives a Snapmaker U1 its own AI, a new touchscreen and a filament colour checker.** It is also the
dashboard and slicer you run the printer from, on your computer and your phone. Free, MIT licensed, no account.

**[Download](https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip)** · **[Online demo](https://deja-vu1.pages.dev/?demo)** · [Install](#install) · [What has been tested](#what-has-been-tested) · [Guides](#guides) · [Changelog](CHANGELOG.md)

[![Latest release](https://img.shields.io/github/v/release/Jbyjre/Deja_VU1?label=release&color=2f6fe4)](https://github.com/Jbyjre/Deja_VU1/releases/latest)
[![MIT licence](https://img.shields.io/badge/licence-MIT-2f6fe4)](LICENSE)
[![Tested on a real U1](https://img.shields.io/badge/tested%20on-a%20real%20U1-2f9e5b)](docs/testing.md)
![Python 3.8 or newer](https://img.shields.io/badge/Python-3.8%2B-lightgrey)

<!-- The film. A new cut goes in every place that .claude/rules/film.md lists. -->
[![Watch the Deja Vu1 film, 4 minutes: a real U1, its own AI, the new screen and the colour checker](docs/img/film.jpg)](https://deja-vu1.pages.dev/welcome#film)

## What it adds to your U1

### A colour checker you build

A small sensor on the side of the printer reads the filament's colour. If the spool on a head is not the colour your
file asks for, Confirm Print says so before you start. It works with any brand, tag or no tag. The holder, the program
and a setup window that walks you through it are included. [Build one](docs/colour-checker.md)

![It reads the colour before you print. Photos: the printed sensor case with its Pico W, the checker being hung on the side of a U1, and a laptop showing the reading: red](docs/img/marketing/colour-checker.jpg)

### Your own AI

Connect the AI you already have: a Claude or ChatGPT plan, a key from any of 29 services, or a model on your own computer.
It starts off, and it can never start a print.

<table>
<tr>
<td width="50%" valign="top"><img src="docs/img/marketing/print-watch.jpg" alt="Your AI watches the print. A frame from the U1's camera with a printed duck, and the AI's note: a thin loose strand of filament arcs across the top"><br><b>It watches prints.</b> It looks through the U1's camera, tells you what is going wrong and can pause if you let it.</td>
<td width="50%" valign="top"><img src="docs/img/marketing/ai-design.jpg" alt="Describe a part and your AI builds it. The app's Parts screen with a phone stand the AI made, its size and weight, and the conversation that asked for it"><br><b>It designs parts.</b> Ask for a phone stand, then for one 5 mm taller. Every version is kept and opens in the slicer.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/img/marketing/ai-code.jpg" alt="Tell your AI to change the app. A request for a card with the four heads, and the card it added to the Printer screen"><br><b>It rebuilds the app for you.</b> Claude Code or Codex can add buttons, cards and colours that <a href="docs/your-changes.md">stay through updates</a>.</td>
<td width="50%" valign="top"><img src="docs/img/marketing/twin.jpg" alt="The 3D twin of a U1 during a print, with each head's temperature, the progress and a slider that goes back through the layers"><br><b>It knows your printer.</b> Ask how the print is going, here or <a href="docs/ai-apps.md">from your own AI app</a>, and see it on the live 3D twin.</td>
</tr>
</table>

### A new screen on the printer

Deja Vu1 can take over the U1's touchscreen: a live drawing of the printer, filament, files, controls and error help,
in ten looks or one you make. You put it on from the app, and Snapmaker's own screen stays one tap away.
[The printer screen](docs/on-printer.md)

![A new screen for the printer itself. A photo of Deja Vu1's screen on a U1, beside four of its ten looks](docs/img/marketing/printer-screen.jpg)

It plays video too. 165 error codes come with Snapmaker's own video, played on the printer, and you can send it any YouTube link.

![Watch the fix on the printer. A photo of a U1 playing Snapmaker's troubleshooting video on its own touchscreen](docs/img/marketing/screen-video.jpg)

### Snapmaker Orca's slicing engine, built in

Put models on the U1's own plate, give each part a head, slice and send. One press installs the engine from
Snapmaker's release. It opens projects from eight slicers, Bambu Studio and OrcaSlicer among them.
[Slicing](docs/slicing-and-models.md)

![Slice it right here. A 3DBenchy on the U1's plate, a head chosen for it and the Slice plate button](docs/img/marketing/slicer.jpg)

### Everything else

- [A first layer check](docs/layer-check.md) that compares layer one with the file, head by head, through the camera.
- [After a stop](docs/when-a-print-stops.md): the last 45 seconds played back, and a new file with only the missing layers.
- All 413 of Snapmaker's [error codes](docs/error-codes.md) in plain words.
- Up to 12 printers, upkeep, filament, time-lapses, automations, ten languages, light and dark.
- Phone alerts, Home Assistant (28 sensors), [sounds and radio](docs/sounds-and-radio.md), [a terminal](docs/terminal.md).

## What has been tested

Deja Vu1 runs on a real Snapmaker U1 with stock firmware, and every part that works with the printer has been run on
it. WLED light strips are the one exception. Snapmaker sponsored that printer through its Innovation Fund.

![Run on a real Snapmaker U1: photos of the printer and its four heads, a print seen through its camera, the colour checker being fitted, its reading on the laptop and Deja Vu1 connected to the printer](docs/img/marketing/tested.jpg)

- **Automated:** 4608 tests passed on 22 December 2026, run with stand-in printers, on Python 3.8 to 3.13.
- **With stand-ins only:** WLED light strips, the colour bench test page and macOS start-up.
- **Colour checker:** measured on 22 real spools on 22 December 2026. With four loaded it names the right one 97 times in 100 ([the benchmark](docs/colour-checker-benchmark.md)). It advises; you decide.

[Every run with its date](docs/testing.md) · [Photos from the printer](docs/evidence/README.md) · [Check it yourself](docs/for-reviewers.md)

## Try it first

The [online demo](https://deja-vu1.pages.dev/?demo) is the whole app with three sample printers, in your browser. Click anything: nothing there
reaches a printer.

## Install

Windows 10 or 11, macOS, Linux or a Raspberry Pi, with Python 3.8 or newer.

1. Download **[Deja_VU1.zip](https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip)** and unzip it into your Documents folder.
2. Open the **Deja_VU1** folder and double-click the file for your computer:

   | Computer | Double-click | The first time |
   |---|---|---|
   | Windows | `start-windows.bat` | It offers to install Python if you have none. On "Windows protected your PC", press **More info**, then **Run anyway**. |
   | Mac | `start-mac.command` | Open **System Settings › Privacy & Security**, press **Open Anyway** and confirm. |
   | Linux, Raspberry Pi | `start-linux.sh` | Most systems already have Python. |

3. In the app, press **Find printers on my network**, or type your U1's IP address. Nothing gets installed on the printer
   unless you choose the new screen.

To look around first, turn on **Watch-only mode** in Settings: Deja Vu1 then sends the printer nothing but Halt.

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
**Updating, or it won't open?** Updates install from **Settings › Updates**, even during a print.
[Getting started](docs/getting-started.md#updating) has a block to paste for both.

## What leaves this computer

There are no usage counts, no analytics and no crash reports. A connection to the internet starts with something you did,
like checking for an update or connecting an AI. [The full list](docs/privacy.md) names every address, and a test fails if
the code can reach one that is missing. [Security](docs/security.md)

## Guides

| | |
|---|---|
| **Start** | [Getting started](docs/getting-started.md) · [Connect a U1](docs/real-printer.md) · [Use it away from home](docs/remote-access.md) · [Back up](docs/backup-and-recovery.md) · [Questions](docs/getting-started.md#questions) |
| **The big features** | [Colour checker](docs/colour-checker.md) · [AI assistant](docs/ai-assistant.md) · [Your AI app](docs/ai-apps.md) · [Your changes](docs/your-changes.md) · [Printer screen](docs/on-printer.md) · [Slicing](docs/slicing-and-models.md) |
| **Prints** | [First layer check](docs/layer-check.md) · [When a print stops](docs/when-a-print-stops.md) · [Error codes](docs/error-codes.md) · [Check a sliced file](docs/check-gcode.md) |
| **How it works** | [Technical overview](docs/technical-overview.md) · [Architecture](docs/architecture.md) · [For reviewers](docs/for-reviewers.md) · [Translating](docs/translating.md) · [`llms.txt`](llms.txt) for AI assistants |

Found a problem? [Open an issue](https://github.com/Jbyjre/Deja_VU1/issues). [Tester mode](docs/beta-testing.md) can write the report for you.

## Build on it

The app is Python's standard library and plain HTML, CSS and JavaScript: no packages, no build step. These parts work
without it, MIT licensed:

- [A stand-in U1](tests/fake_moonraker.py) for building printer tools with no printer on your desk.
- [A G-code checker](docs/check-gcode.md) for the command line, and a GitHub Action that runs it on every push.
- [The colour sensor's messages](docs/colour-sensor-api.md), for a sensor of your own design.
- [An OrcaSlicer plugin](orca-plugin/README.md) that hands a sliced file to Deja Vu1.

[CONTRIBUTING.md](CONTRIBUTING.md) has the house rules and [CLAUDE.md](CLAUDE.md) the notes for AI coding sessions.

## Credits and licence

One maker writes Deja Vu1 with an AI coding assistant, [Claude Code](https://claude.com/claude-code), and U1 owners test
it. Every change is in the public history. The code is MIT licensed ([LICENSE](LICENSE)); `orca-plugin/` carries
OrcaSlicer's AGPL 3.0. [CREDITS.md](CREDITS.md) lists every project it talks to or builds on. Print in the photos: the
Iron Man Duck by The Duck Vault.

Snapmaker and U1 are trademarks of Snapmaker. Deja Vu1 is an independent project, not made or endorsed by Snapmaker.
