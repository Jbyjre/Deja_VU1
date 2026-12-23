# Deja Vu1

A free app for the Snapmaker U1. It checks which colour is really loaded, lets your own AI watch the print, and gives the
printer a new touchscreen. It runs on your computer, and you open it there or on your phone.

[![Deja Vu1 on a U1: the colour checker, your own AI, the new screen and the slicer](docs/img/marketing/hero.jpg)](https://deja-vu1.pages.dev/welcome)

**[Download](https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip)**, or **[try it in your browser](https://deja-vu1.pages.dev/?demo)** first. The online version comes with three made-up printers,
so there's nothing to install and nothing you can break.

<details open>
<summary>The film, 4 minutes 30 seconds (press to hide or show)</summary>
<br>
<picture>
<source media="(prefers-reduced-motion: reduce)" srcset="frontend/img/film-poster.jpg">
<source type="image/avif" srcset="docs/img/film.avif">
<img src="frontend/img/film-poster.jpg" width="100%" alt="The Deja Vu1 film: a real U1, your own AI, the colour checker and the new screen">
</picture>
</details>

[Watch the film on YouTube](https://youtu.be/4jVRlqfx6X8), with sound

## What it adds to a U1

The U1 holds four spools and trusts you to say what each one is. It can read the tag on Snapmaker's own. Load any other brand
in the wrong place and nothing says so until you see the print.

| | A U1 by itself | With Deja Vu1 |
|---|---|---|
| **Which colour is loaded** | Reads the tag on Snapmaker's own spools. You pick the colour for the rest. | A sensor looks at the plastic, whoever made it. |
| **Watching a print** | Spots spaghetti and things left on the plate. | Your own AI says what it sees, answers questions, and can pause if you let it. |
| **The first layer** | You look at it. | The camera compares it with your file and names two swapped spools. |
| **An error code** | A code and a short message. | All 413 codes in plain words, with Snapmaker's repair video playing on the printer. |
| **A print that failed halfway** | Start again from layer one. | Print only the missing part and glue it on. |
| **Slicing** | In Snapmaker Orca, on its own. | The same engine, in the same window as your printer. |

## The colour checker

<img align="right" width="320" src="docs/img/u1/checker-on-printer.jpg" alt="Two hands fitting the colour checker to the side of a U1">

A small sensor sits in a printed case on the side of the printer. The filament runs past it on the way in, and it reads
the colour of the plastic itself, so the brand doesn't matter.

I read 22 of my own spools with it, 244 readings in all, then fixed what the readings showed was wrong. The table has both
sets of numbers.

It still mixes up azure and cyan, and see-through filament fools it. So it warns you, and you decide.

You can [build one](docs/colour-checker.md): the parts, the files to print and the wiring are all there.

<br clear="all">

[![Results table. With four spools loaded the checker names the right one 97.1 percent of the time, up from 91.3 before the test; guessing gets 25. False alarms went from 3 of 16 to none](docs/img/marketing/benchmark.jpg)](https://deja-vu1.pages.dev/benchmark)

## Your own AI

![A loose strand of plastic on a printed duck, seen by the camera, and the message your AI sends about it](docs/img/marketing/print-watch.jpg)

Connect Claude or ChatGPT if you pay for one, a key from any of 29 services, or a model on your own computer. Then:

- **It watches the print** through the printer's camera, tells you what's going wrong, and pauses if you said it may.
- **It makes parts.** Ask for a phone stand, then ask for it 5 mm taller. It checks the size and the shape, keeps every
  version and opens it in the slicer.
- **It changes the app.** Ask for a button, a card or another colour. Your changes stay when the app updates.

It can't start a print. It opens the window where you do. With no AI connected, the app never mentions one.
[How to connect it, and what it may do](docs/ai-assistant.md)

## A new screen for the printer

![Deja Vu1 running on a U1's touchscreen, beside two of its other looks](docs/img/marketing/printer-screen.jpg)

You put it on from the app. It shows your print, files, spools, controls and error help, in ten looks or one you design.
It plays Snapmaker's repair videos and YouTube links too. Snapmaker's own screen stays one tap away.
[How to put it on](docs/on-printer.md)

## The slicer

![A 3DBenchy on the U1's plate in Deja Vu1's slicer](docs/img/marketing/slicer.jpg)

This is Snapmaker Orca's slicing engine, installed from their release with one press. Drop in a model, give each part a head, slice it
and send it. Projects from Bambu Studio, OrcaSlicer and six other slicers open as they are.

## What else it does

Up to 12 printers on one page. Filament stock and upkeep reminders. Time-lapses, and the last 45 seconds before a stop,
played back. Phone alerts and Home Assistant (28 sensors). Rules like "tell me at 50 %". Ten languages, light and dark.

## What has been tested

![Photos from a real U1: a print seen through its camera, the heads, the app connected to it and the checker lit up](docs/img/marketing/tested.jpg)

Every part that works with the printer has run on a real U1 with Snapmaker's own firmware, except WLED light strips.
Snapmaker sponsored that printer through its Innovation Fund.

- **Automated:** 4632 tests, run with stand-in printers. On 23 December 2026, 4623 passed and 9 were skipped.
- **Stand-ins only:** WLED light strips, and starting it on a Mac.
- **The checker's numbers** come from one sensor and 22 spools.
- **The AI misses things.** Don't leave a printer alone because of it.

[Every test, what it ran on and when](docs/testing.md)

## Install

You need Windows 10 or 11, a Mac, Linux or a Raspberry Pi, and Python 3.8 or newer.

1. Download the zip from the top of this page and unzip it into your Documents folder.
2. Open the **Deja_VU1** folder and double-click the file for your computer:

   | Computer | Double-click | The first time |
   |---|---|---|
   | Windows | `start-windows.bat` | It offers to install Python if you have none. On "Windows protected your PC", press **More info**, then **Run anyway**. |
   | Mac | `start-mac.command` | Open **System Settings › Privacy & Security**, press **Open Anyway** and confirm. |
   | Linux, Raspberry Pi | `start-linux.sh` | Most systems already have Python. |

3. In the app, press **Find printers on my network**, or type your U1's IP address.

Nothing gets installed on the printer unless you choose the new screen. To look around first, turn on **Watch-only mode** in
Settings: the app then sends the printer nothing but Halt.

<a name="update"></a>Updates install from Settings, even during a print. If the button can't help, [update in one paste](docs/getting-started.md#updating).

<details>
<summary><b>Or paste one block</b></summary>
<br>

It downloads the newest release into Documents and starts it. Run it again any time to repair the app; your settings and
files stay.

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

</details>

Stuck, or want a step-by-step version? [All the guides are here](docs/README.md).

## What leaves this computer

There are no usage counts, no analytics and no crash reports. The app goes online only for something you asked for, like an
update or your AI, and [this list](docs/privacy.md) names every address it can reach.

## Take it apart

It's Python's standard library and plain HTML, CSS and JavaScript, with no packages and no build step. Four pieces work without the app: a stand-in U1 to test your
own tools against, a G-code checker for the command line and GitHub, the colour sensor's message format, and an OrcaSlicer
plugin. [Start here](CONTRIBUTING.md).

Found a problem? [Tell me about it](https://github.com/Jbyjre/Deja_VU1/issues).

## Credits

I'm one maker, and I write Deja Vu1 with an AI coding assistant, Claude Code. U1 owners test it, and every change is in the
public history. The code is MIT licensed; the plugin in `orca-plugin/` carries OrcaSlicer's AGPL 3.0. [CREDITS.md](CREDITS.md)
lists every project it talks to or builds on. The duck in the photos is the Iron Man Duck by The Duck Vault.

Snapmaker and U1 are trademarks of Snapmaker. Deja Vu1 is an independent project, not made or endorsed by Snapmaker.
