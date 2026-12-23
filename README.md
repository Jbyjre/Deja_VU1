# Deja Vu1

[![A Snapmaker U1 with notes drawn on the photo: all four heads, new screen, checks the spool's colour, your AI watches from in here](docs/img/marketing/hero.jpg)](https://deja-vu1.pages.dev/welcome)

**Give your Snapmaker U1 an AI, a new screen and an eye for colour.** Deja Vu1 is a free app that runs on your own
computer and works the printer over your home network, from that computer or your phone. The slicer is in there too.

**[Download](https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip)** · **[Try it in your browser](https://deja-vu1.pages.dev/?demo)** · [Install](#install) · [What has been tested](#what-has-been-tested) · [Guides](#guides) · [Changelog](CHANGELOG.md)

[![Latest release](https://img.shields.io/github/v/release/Jbyjre/Deja_VU1?label=release&color=2f6fe4)](https://github.com/Jbyjre/Deja_VU1/releases/latest)
[![MIT licence](https://img.shields.io/badge/licence-MIT-2f6fe4)](LICENSE)
[![Tested on a real U1](https://img.shields.io/badge/tested%20on-a%20real%20U1-2f9e5b)](docs/testing.md)
![Python 3.8 or newer](https://img.shields.io/badge/Python-3.8%2B-lightgrey)

<!-- The film. A new cut goes in every place that .claude/rules/film.md lists. -->
[![Watch the Deja Vu1 film, 4 minutes 30 seconds: a real U1, your own AI, the colour checker and the new screen](docs/img/film.jpg)](https://deja-vu1.pages.dev/welcome#film)

Load orange where the file wants red, and Deja Vu1 tells you before the print starts. Start it anyway, and the printer's
camera looks again once the first layer is down.

## A colour checker you build yourself

<img align="right" width="340" src="docs/img/u1/checker-on-printer.jpg" alt="Two hands fitting the colour checker to the side of a U1">

It's a small sensor in a printed case that hangs on the side of the printer and looks at the plastic on its way in.
Any brand works, with a tag or without.

**We tested it on 22 real spools and published every reading, bad ones included.** With four loaded, it names the right
one 97 times in 100. It never cried wolf on a right spool, and of 224 wrong ones it let 4 through.

It mixes up azure and cyan, and see-through filament fools it. What it says is advice, so a wrong call never stops your print.

The parts, the files to print and a setup window that walks you through it are all here. [Build one](docs/colour-checker.md)

<br clear="all">

[![Bar chart, which spool is that? With two spools loaded it names the right one 99 percent of the time, with three 98.1, with four 97.1. Guessing would get 50, 33 and 25](docs/img/marketing/benchmark.jpg)](https://deja-vu1.pages.dev/benchmark)

**[Open the live chart](https://deja-vu1.pages.dev/benchmark)**, load any four of those spools and see what it says.

<details>
<summary><b>What 244 readings changed</b></summary>
<br>

| | Before | After |
|---|---|---|
| Names one spool right, four loaded | 91.3 % | **97.1 %** |
| Names all four right | 67.0 % | **94.3 %** |
| Warned about a spool that was right | 3 of 16 | **0 of 16** |

- **The holder turned white.** The black one swallowed so much light that a green spool read as nearly black.
- **Black fixes itself.** Black, dark grey and even lavender all came out as pure black, because the white holder threw
  light back at the sensor while it was learning what black looks like. Now the darkest real strand sets it.
- **Brightness counts half.** Move a strand one millimetre and it reads darker, while its colour hardly moves.

[Where it still goes wrong](docs/colour-checker-benchmark.md#where-it-still-goes-wrong) · [Every raw count](frontend/benchmark/bench-2026-12-22.json)

</details>

## Your own AI, looking after the printer

![A loose strand of plastic on a printed duck, circled and enlarged. Your AI checks the print while you're at work](docs/img/marketing/print-watch.jpg)

Connect the AI you already pay for (Claude or ChatGPT), a key from any of 29 services, or a model on your own computer. It
looks through the printer's camera, tells you what's going wrong, and pauses the print if you've said it may.

<img align="left" width="430" src="docs/img/marketing/ai-design.jpg" alt="Design a phone stand for me, with a slot for the charging cable. The stand the AI made, with its slot pointed out">

**It makes parts.** Ask for a phone stand, then ask for it 5 mm taller. It checks the size and whether the shape will
print, keeps every version and opens them in the slicer.

**It can't start a print.** It opens the Confirm Print window and the last tap is yours. It's off until you connect one.
[What it may and may not do](docs/ai-assistant.md)

<br clear="all">

<img align="right" width="430" src="docs/img/marketing/ai-code.jpg" alt="Add a card with my four heads, make it all orange. The app in orange, with the card the AI built">

**It rebuilds the app.** Tell Claude Code or Codex you want a button, a card or a different colour, and it's there. Your
changes [stay when the app updates](docs/your-changes.md).

**Prefer your own AI app?** Claude Desktop, for one, can [read the printer](docs/ai-apps.md) and tell you how the print is
going.

<br clear="all">

## A new screen for the printer

![A photo of Deja Vu1 running on a U1's touchscreen, beside three of its other looks](docs/img/marketing/printer-screen.jpg)

<img align="right" width="430" src="docs/img/marketing/screen-video.jpg" alt="A photo of a U1 playing Snapmaker's troubleshooting video on its own touchscreen">

You put it on from the app. It draws your printer live as it moves, and has your files, spools, controls and error help,
in ten looks or one you design. Snapmaker's own screen stays one tap away. [The printer screen](docs/on-printer.md)

It also plays video. 165 error codes have a repair video from Snapmaker, and now it plays right where you're doing the
repair. Send it any YouTube link you like.

<br clear="all">

## The slicer is built in

<img align="left" width="430" src="docs/img/marketing/slicer.jpg" alt="A 3DBenchy on the U1's plate in Deja Vu1's slicer">

This is Snapmaker Orca's own slicing engine, installed from their release with one press. Drop a model on the plate, give
each part a head, slice it and send it.

Projects from eight slicers open as they are, Bambu Studio and OrcaSlicer included. [Slicing](docs/slicing-and-models.md)

<br clear="all">

## Try it first: borrow Lenny

[![Lenny, a U1 in the browser, with notes: drag his print back and forth, jam a head, he won't mind](docs/img/marketing/lenny.jpg)](https://deja-vu1.pages.dev/?demo)

[The online demo](https://deja-vu1.pages.dev/?demo) is the whole app with three made-up printers: Lenny, Big Bertha and Walter. You run them. Speed a
print up, put the wrong spool on, cut the Wi-Fi. No real printer is on the other end.

<details>
<summary><b>What else is in it</b></summary>
<br>

- [A first layer check](docs/layer-check.md) that compares layer one with the file, head by head, through the camera.
- [After a stop](docs/when-a-print-stops.md): the last 45 seconds played back, and a new file with only the missing layers.
- All 413 of Snapmaker's [error codes](docs/error-codes.md) in plain words.
- Up to 12 printers, upkeep, filament, time-lapses, automations, ten languages, light and dark.
- Phone alerts, Home Assistant (28 sensors), [sounds and radio](docs/sounds-and-radio.md), [a terminal](docs/terminal.md).

</details>

## What has been tested

![Photos from a real U1: a print seen through its camera, the heads, the app connected to it and the checker lit up](docs/img/marketing/tested.jpg)

Deja Vu1 runs on a real Snapmaker U1 with stock firmware. Every part that works with the printer has been run on it, with
one exception: WLED light strips. Snapmaker sponsored that printer through its Innovation Fund.

- **Automated:** 4630 tests passed on 22 December 2026, run with stand-in printers, on Python 3.8 to 3.13.
- **With stand-ins only:** WLED light strips and macOS start-up.
- **Colour checker:** one sensor, 22 spools, 22 December 2026. It gives advice, and you decide.
- **AI:** it can miss things. Treat it as a second pair of eyes, and don't leave a printer alone because of it.

[Every run with its date](docs/testing.md) · [Photos from the printer](docs/evidence/README.md) · [How it decides](docs/how-it-decides.md) · [Check it yourself](docs/for-reviewers.md)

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
