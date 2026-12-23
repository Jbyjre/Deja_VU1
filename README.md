# Deja Vu1

A free, feature-packed app for the Snapmaker U1. It checks which colour is really loaded, lets your own AI watch the print, puts
a custom UI on the printer's touchscreen and has a full-stack slicer built in. It runs on your own computer, and you can open it
there or on your phone.

**[Download it](https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip)**, or **[try it in your browser](https://deja-vu1.pages.dev/?demo)** first.
The one in the browser has three made-up printers, so you can press anything without breaking something.

<details open>
<summary>The film, 4 minutes 30 seconds (press to hide or show)</summary>
<br>
<picture>
<source media="(prefers-reduced-motion: reduce)" srcset="frontend/img/film-poster.jpg">
<source type="image/avif" srcset="docs/img/film.avif">
<img src="frontend/img/film-poster.jpg" width="100%" alt="The Deja Vu1 film: a real U1, your own AI, the colour checker and the custom UI">
</picture>
</details>

[Watch the film on YouTube](https://youtu.be/4jVRlqfx6X8), with sound

<table>
<tr>
<td width="50%" valign="top"><a href="#the-colour-checker"><img src="docs/img/u1/checker-wired.jpg" alt="The colour checker hooked onto the side of a U1, wired to a Raspberry Pi Pico W on the table"></a><br><b>Colour checker</b><br>A sensor you build reads the plastic itself.</td>
<td width="50%" valign="top"><a href="#your-own-ai"><img src="docs/img/u1/strand.jpg" alt="A red and yellow printed duck seen by the U1's camera, with a loose strand of filament on it"></a><br><b>Your own AI</b><br>It watches the print and tells you what it sees.</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="#a-custom-ui-for-the-printer"><img src="docs/img/u1/ui-dark.jpg" alt="The custom UI on a U1: a line drawing of the printer, the time, the four heads and a Start a print button"></a><br><b>Custom UI</b><br>The printer's touchscreen, redone. It plays video too.</td>
<td width="50%" valign="top"><a href="#a-full-stack-slicer"><img src="frontend/img/slicer-paint.jpg" alt="The slicer with a 3DBenchy painted in blue, white and orange"></a><br><b>Full-stack slicer</b><br>Everything from a bare model to a running print.</td>
</tr>
</table>

## The colour checker

The U1 can read the tag on Snapmaker's own spools. For any other brand it goes by the colour you picked on the screen, so if you
load blue where the file wants red, you usually find out when it's already printing.

I built a small sensor for that. The filament runs past it on the way into the printer and it looks at the colour of the plastic,
so it doesn't matter who made the spool. The app compares what it saw with your file, and warns you before you press print.

<table>
<tr>
<td width="50%" valign="top"><img src="docs/img/u1/checker-sensor.jpg" alt="The parts of the checker: a blue AS7341 sensor board with its light on, coloured wires, a green Pico W and the printed lid and case"><br>The blue board is the sensor. The green one is a Raspberry Pi Pico W, which sends the colour to the app.</td>
<td width="50%" valign="top"><img src="docs/img/u1/checker-strand.jpg" alt="The finished sensor case on the U1 with a strand of grey filament going in"><br>In its case on the printer, with filament going in.</td>
</tr>
</table>

I tested it on 22 of my own spools. The first round turned up three things that were wrong, so I fixed those and scored it again.
The chart shows both rounds.

<a href="https://deja-vu1.pages.dev/benchmark"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/marketing/benchmark-dark.png"><img src="docs/img/marketing/benchmark.png" alt="Bench results. With four spools loaded the checker names the right one 97.1 percent of the time, up from 91.3 before the fixes, where guessing gets 25. False alarms went from 3 of 16 to none"></picture></a>

It still mixes up azure and cyan, and see-through filament fools it. That's why it only gives you advice and never blocks a
print. If you'd like to build one, [the parts, the files to print and the wiring are here](docs/colour-checker.md).

## Your own AI

You can connect the Claude or ChatGPT plan you already pay for, a key from any of 29 services, or a model on your own computer.

It looks through the printer's camera every few minutes while a print runs. If something looks wrong it tells you what it sees, and
it can pause the print if you've said it may. When I gave it the pictures of the duck at the top of this page, it pointed out the
thin strand of filament hanging off it.

It can also make parts. I asked for a phone stand with a slot for the charging cable, and it built one, measured it and checked
that it would slice. This is that conversation:

![The app's AI page: a blue phone stand in 3D with its size and weight, and the conversation that made it at the right](frontend/img/ai-part.jpg)

If you want the app itself to be different, you can ask for that too, and your changes stay when the app updates. What it can't
do is start a print, because it only opens the window where you do. If you never connect an AI, the app never mentions one.
[How to connect yours, and what it may do](docs/ai-assistant.md)

## A custom UI for the printer

This replaces what the U1 shows on its own touchscreen, and you put it there from the app. You get your print, files, spools,
temperatures and controls, and help in plain words when there's an error code. There are ten looks to pick from, or you can make
your own.

<table>
<tr>
<td width="33%" valign="top"><img src="docs/img/u1/ui-light.jpg" alt="The custom UI in its light look on a U1, with four heads and a green Start button"><br>The light look</td>
<td width="33%" valign="top"><img src="docs/img/u1/ui-temps.jpg" alt="The Temperatures page on a U1, with a row for each head and the bed"><br>Temperatures</td>
<td width="33%" valign="top"><img src="docs/img/u1/ui-video.jpg" alt="Snapmaker's Toolhead Swapping Anomaly video playing on the U1's own screen"><br>Snapmaker's repair video, on the printer</td>
</tr>
</table>

It plays video as well. Snapmaker has a repair video for 165 of the error codes, and you can watch it right there while you fix the
printer. You can also send it any YouTube link. Snapmaker's own screen is still on the printer, and you can switch back to it
whenever you like. [How to put it on](docs/on-printer.md)

## A full-stack slicer

This is a big one. You bring in a model, arrange it, cut it, paint it in up to four colours, add supports, slice it, look through
the layers and send it to the printer, all in the same window. Projects from Bambu Studio, OrcaSlicer and six other slicers open
in it too.

![Looking through a sliced 3DBenchy layer by layer, with the print time, filament and cost at the left](frontend/img/slicer-preview.jpg)

Snapmaker Orca's own engine does the slicing, and the app installs it from their release with one press. Before anything prints, the
app compares the file with what's in the printer and tells you if something doesn't match.

## The rest of it

There's a lot more in here than those four, and [the demo](https://deja-vu1.pages.dev/?demo) is the quickest way to see it:

- up to 12 printers on one page, with their cameras
- all 413 error codes in plain words, with the steps to fix each one
- a first layer check, which can tell you that two spools are swapped
- the last 45 seconds before a print stopped, played back, and a way to print only the part that's missing
- filament stock, upkeep reminders, time-lapses, and rules like "tell me at 50 %"
- alerts on your phone, and Home Assistant (28 sensors)
- ten languages, and a light and a dark look

Here's how that compares with a U1 on its own:

| | A U1 by itself | With Deja Vu1 |
|---|---|---|
| Which colour is loaded | Reads the tag on Snapmaker's own spools. You pick the colour for the rest. | A sensor looks at the plastic, whoever made it. |
| Watching a print | Spots spaghetti and things left on the plate. | Your own AI says what it sees, answers questions, and can pause if you let it. |
| The touchscreen | Snapmaker's screen. | A custom UI with ten looks, and it plays video. |
| The first layer | You look at it. | The camera compares it with your file. |
| An error code | A code and a short message. | Plain words and the steps, on the printer too. |
| Slicing | In Snapmaker Orca, a separate program. | The same engine, in the same window as your printer. |

## What has been tested

<table>
<tr>
<td width="50%" valign="top"><img src="docs/img/u1/app-laptop.jpg" alt="A laptop running Deja Vu1, with a 3D copy of the printer and the printer's camera on the screen"><br>The app on my laptop, connected to the U1</td>
<td width="50%" valign="top"><img src="docs/img/u1/heads.jpg" alt="The four heads of the same U1, seen from above"><br>The same printer and its four heads</td>
</tr>
</table>

Every part that works with the printer has run on my U1, with Snapmaker's own firmware on it, except WLED light strips. Snapmaker
sponsored that printer through its Innovation Fund.

There are 4632 automated tests too, run with stand-in printers. On 23 December 2026, 4623 passed and 9 were skipped. Starting the
app on a Mac has only been tested that way so far, and so have the WLED strips.

The checker's numbers come from one sensor and 22 spools, so yours may do a bit better or worse. And the AI does miss things, so
please don't leave a printer alone because of it. [Every test, what it ran on and when](docs/testing.md)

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

Nothing gets installed on the printer unless you choose the custom UI. If you'd rather look around first, turn on **Watch-only
mode** in Settings, and the only thing the app will send to the printer is Halt.

<a name="update"></a>Updates install from Settings, even during a print. If that button doesn't work for some reason, you can [update in one paste](docs/getting-started.md#updating).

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

If you get stuck or want every step spelled out, [all the guides are here](docs/README.md).

## What leaves this computer

There are no usage counts, no analytics and no crash reports. The app only goes online for something you asked for, like an update or
your AI, and [this list](docs/privacy.md) names every address it can reach.

## Take it apart

It's written with Python's standard library and plain HTML, CSS and JavaScript, so there are no packages to install and nothing to
build. Four pieces of it work without the app: a stand-in U1 you can test your own tools against, a G-code checker for the command
line and GitHub, the colour sensor's message format, and an OrcaSlicer plugin. [Start here](CONTRIBUTING.md) if you want to change
something.

If you find a problem, please [tell me about it](https://github.com/Jbyjre/Deja_VU1/issues).

## Credits

I'm one maker, and I write Deja Vu1 with an AI coding assistant, Claude Code. U1 owners test it, and every change is in the
public history. The code is MIT licensed; the plugin in `orca-plugin/` carries OrcaSlicer's AGPL 3.0. [CREDITS.md](CREDITS.md)
lists every project it talks to or builds on. The duck in the photos is the Iron Man Duck by The Duck Vault.

Snapmaker and U1 are trademarks of Snapmaker. Deja Vu1 is an independent project, not made or endorsed by Snapmaker.
