# Deja Vu1

A free, feature-packed app for the Snapmaker U1. It checks which colour is really loaded, lets your own AI watch the print and puts
a custom UI on the printer's touchscreen. A slicer comes bundled, with Snapmaker Orca's own engine. It runs on your own computer,
and you can open it there or on your phone.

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
<td width="50%" valign="top"><a href="#it-checks-the-colour-before-you-print"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/img/u1/checker-wired.jpg"><source type="image/avif" srcset="docs/img/readme/checker.avif"><img src="docs/img/u1/checker-wired.jpg" width="100%" alt="The colour checker on a U1, then the sensor reading the filament, then a warning that head 1 has the wrong colour"></picture></a><br><b>Colour checker</b><br>A sensor you build reads the plastic itself, so the brand doesn't matter.</td>
<td width="50%" valign="top"><a href="#your-own-ai-keeps-an-eye-on-it"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/img/u1/strand.jpg"><source type="image/avif" srcset="docs/img/readme/ai.avif"><img src="docs/img/u1/strand.jpg" width="100%" alt="The AI spots a loose strand on a printed duck, builds a phone stand, then turns the app orange and adds a card"></picture></a><br><b>Your own AI</b><br>It watches through the printer's camera, and it can design parts for you.</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="#a-custom-ui-for-the-printers-own-screen"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/img/u1/ui-dark.jpg"><source type="image/avif" srcset="docs/img/readme/screen.avif"><img src="docs/img/u1/ui-dark.jpg" width="100%" alt="Pages of the custom UI, its looks side by side, and a repair video playing on the printer's screen"></picture></a><br><b>Custom UI</b><br>The U1's touchscreen, redone. It even plays YouTube videos.</td>
<td width="50%" valign="top"><a href="#a-slicer-comes-bundled"><picture><source media="(prefers-reduced-motion: reduce)" srcset="frontend/img/slicer-paint.jpg"><source type="image/avif" srcset="docs/img/readme/slicer.avif"><img src="frontend/img/slicer-paint.jpg" width="100%" alt="A boat turning on the plate, sliced and shown layer by layer, then checked before printing"></picture></a><br><b>Bundled slicer</b><br>Snapmaker's own slicing engine, in the same window as your printer.</td>
</tr>
</table>

## It checks the colour before you print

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

I tested it on 22 of my own spools. With four of them loaded it names the right one 97.1 % of the time. Azure and cyan still fool
it, and so does see-through filament, so it only ever gives advice and never blocks a print.
[The whole bench test](https://deja-vu1.pages.dev/benchmark) has every number. If you'd like to build one,
[the parts, the files to print and the wiring are here](docs/colour-checker.md).

## Your own AI keeps an eye on it

You connect an AI you already use: your Claude or ChatGPT plan, a key from any of 29 services, or a model on your own computer.
It looks through the printer's camera every few minutes while you're out, and if something looks wrong it tells you in plain
words. It can pause the print as well, but only if you've said it may. When I gave Claude a picture of the duck up top, it pointed
out the thin strand of filament on the front.

### Ask for a part and it makes one

You say what you need, and it builds the part, measures it and checks that it will slice. If it isn't right yet you just say so,
and the version before is kept. The picture is from the product page, which draws a phone stand for this request. Press it there
and you can turn the stand yourself.

![A chat asking for a phone stand with a cable slot, the four steps the AI took, and the blue stand with its sizes](docs/img/readme/part.jpg)

### It can change the app for you, too

Ask Claude Code, Codex or any other AI that can edit files, and it builds what you want into your own copy of the app. It keeps its
work in a folder of yours, so an update never touches it.

![The app turned orange, with a new card listing the four heads](frontend/img/ai-code.jpg)

An AI can't start a print either, because it only opens the window where you do. If you never connect one, the app never mentions
AI. [How to connect yours, and what it may do](docs/ai-assistant.md)

## A custom UI for the printer's own screen

This replaces what the U1 shows on its touchscreen, and you put it there from the app. You get your print, files, spools,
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
printer. You can also send it any YouTube link. Snapmaker's own screen is still in there, and you can go back to it whenever you
like. [How to put it on](docs/on-printer.md)

## A slicer comes bundled

You bring in a model, move it, cut it, paint it in up to four colours, add supports, slice it, look through the layers and send it
to the printer, all in the same window. Snapmaker Orca's engine does the slicing, and the app installs it from their release with
one press. Projects from Bambu Studio, OrcaSlicer and six other slicers open in it too. You can
[try it on the product page](https://deja-vu1.pages.dev/welcome#slicer), where a small slicer of my own does the slicing in your
browser.

![Looking through a sliced 3DBenchy layer by layer, with the print time, filament and cost at the left](frontend/img/slicer-preview.jpg)

Before anything prints, the app compares the file with what's in the printer and tells you if something doesn't match.

## Those were four features. This is the app.

**On the printer:** a live 3D copy of your U1 · pause, resume, cancel · temperatures · move the heads · extrude and retract ·
fans and lights · skip one object · chamber climate · WLED lights · G-code console · the printer's own buttons · live readings ·
watch-only mode

**Watching:** live camera · a faster camera · a wall of cameras · time-lapses · first layer check · the last 45 seconds before a
stop · print only the missing part

**Slicing and files:** paint a model · paint your supports · cut a model · mixed nozzle sizes · colours by height · colour blends ·
more colours than heads · prime tower · calibration prints · print one object at a time · layer by layer preview · Bambu Studio
files on a U1 · projects from eight slicers · photo to print · find models · files on the printer · print queue · a check before
every print · cost of every print · see a model on your desk in AR

**Care:** all 413 error codes in plain words · Snapmaker's repair videos · bed mesh map · head care · head offsets · heater
tuning · vibration tuning · upkeep reminders · logbook · filament stock · print history · farm history · backup and restore

**Away from the desk:** phone alerts · works on your phone · send a file to your phone · rules like "tell me at 50 %" · Home
Assistant (28 sensors) · up to 12 printers on one page · farm desk · choose who may open it · ask from Claude's own app

**And more:** YouTube on the printer · add-ons · search for anything · updates in one press · ten languages · light and dark ·
colour-blind safe colours · radio · ten games · sounds

## When this happens, here's the difference

| | With just the U1 | With Deja Vu1 |
|---|---|---|
| You loaded the wrong colour | You notice while it's printing. Only Snapmaker's own spools have a tag it can read. | The app tells you before you press print, whoever made the spool. |
| Something goes wrong while you're out | It can spot spaghetti and things left on the plate. | Your own AI looks through the camera, says what it sees, and pauses if you let it. |
| An error code comes up | You get a short message and look the rest up on Snapmaker's wiki. | You get the steps in plain words, and Snapmaker's repair video on the printer if there is one. |
| Two spools are swapped | You see it when you look at the first layer. | The camera compares the first layer with your file and names the two heads. |
| A print fails halfway | You start again from the first layer. | You print only the missing part and glue it on. |
| You want to slice something | You open Snapmaker Orca, which is a separate program. | You do it in the same window as your printer, with the same engine. |
| You'd like another touchscreen | You get Snapmaker's screen as it comes. | There are ten looks, or you make your own. |

## It runs on a real U1, like yours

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
