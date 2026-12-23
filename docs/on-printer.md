# A custom UI for the printer's own screen

![Deja Vu1's custom UI on a U1: a line drawing of the printer, the time, the four heads and a Start a print button](img/u1/ui-dark.jpg)

Deja Vu1 can take over the U1's 480 x 320 touchscreen. The printer can also serve the phone page to any phone or computer on your network, and
once it's set up, no computer has to stay on for either of them. The custom UI stays through restarts until you give Snapmaker's screen back or a
firmware update removes it. If you'd rather try it first, **Only until the next restart** undoes itself.

It runs on my U1 with stock firmware and Root Access. Using it there turned up faults that I've since fixed: more than one copy of the screen
drawing at once, a screen that didn't stay on the printer, and messages that said you needed a computer. The automated tests use a simulated
screen, a stand-in screen program and a stand-in printer.

## What you see

**Home** follows the layout of Snapmaker's own screen. At the top there's a status bar with the head in use, its nozzle size and temperature, the
bed, the chamber, the camera, the network and Wi-Fi. On the left are three square buttons (Control, Settings, Files). Then there's a card with the
four filament circles, and one with a line of words and the Start button. During a print that last card shows the file, the percentage, the time
left, the bar, Pause and Stop. Every other page has a back arrow.

**Control** has four tabs:

- *Control* has cards for the heated bed, printing speed, fan speed and the LED strip. A card opens with minus and plus, presets (PLA 60°, PETG 80°,
  TPU 50° for the bed, and the same materials for the nozzle) and Off.
- *Toolheads* lets you pick a head, see its nozzle size and temperature, set the temperature, attach it, and retract or extrude 10 mm at 5 mm a
  second. The printer refuses to extrude when it's cold, and the screen tells you that first.
- *Movement* has steps of 10, 1 or 0.1 mm, a ring of arrows for X and Y, Z up and down, home, and the head's live position. It won't move an axis the
  printer hasn't homed, and during a print it asks once before it moves.
- *More* has Temps, Calibrate, Queue, Leave a note, Phone, Connections (Wi-Fi, network and camera), Help and the filament sensor test.

**Filament** draws each head's spool in its colour, with the material and temperature. Tap a spool for a turning drawing of it with Feed, Use and Heat.
Feed loads it with the printer's own `AUTO_FEEDING EXTRUDER=n`, and Use picks that head (`T0` to `T3`). Both wait during a print. Loading Mode and
Unloading Mode let you pick several heads. Unloading uses a macro the printer lists whose name says UNLOAD, and if there isn't one, the screen says so
and points you to Snapmaker's screen, because it won't guess at a command.

**Temperatures** sets each head and the bed in steps of 5 degrees, with presets for PLA, PETG and TPU and All off. **Calibrate** runs the bed map (it
homes first if it has to), input shaping, and heater tuning for a head or the bed. It asks once, says how long each one usually takes, ticks the steps as
the printer reports them, and tells you when the printer refuses.

**Files** lists what's on the printer, newest first, with the time, grams, colours and the slicer's picture if the file has them. It reads files from
Snapmaker Orca, OrcaSlicer, Bambu Studio, PrusaSlicer, SuperSlicer and Cura. If a `.gcode.3mf` project has several plates, it asks which one to print and
only takes that one out. When you open a file it says when it would finish if you started now, and points it out if that's between 11 PM and 7 AM. A
note, such as a colour that isn't the loaded one or a file sliced for another printer, never stops the print.

While the printer is busy you can press Print next on a file. Up to ten wait in Controls, Queue, where you can move one up or take it out. When a print
ends, a card offers the next one. You take the print off and press Plate's clear, start, because nothing starts by itself.

**The live twin** comes up after two minutes without a touch during a print (Settings, Screen, Live twin after: 1 minute, 2, 5 or Never). It's a drawing
of the printer in which the head is where the printer says it is. The screen reads the G-code file that's printing and adds the layers as the print moves
on, so the nozzle sits on the line that's being drawn. You can choose between *Case* (the whole machine), *Open* (the case cut away) and *Drawing* (ink on
paper, with the X, Y and Z figures and a numbered balloon on each head). There are four angles, you can drag to turn it, and Spin turns it for you. On the
full-screen view, a strip next to the machine takes you back through the layers. Tap **Live**, or leave it for 30 seconds, to follow the print again. A touch
closes it. If nobody touches the screen, it can also dim to a large ring with the time left, or go dark (Settings, Screen).

**When something goes wrong** and the printer gives a code such as `0002-0523-0000-0026`, a card says what happened, on which head, and what to do step by
step. The words come from the same table the app uses ([Error codes](error-codes.md)). Messages without a code ("Timer too close", "Move out of range" and
nine more) get the same kind of card. After a shutdown it has a Restart firmware button, and if the printer refuses that, the screen says so.

- **Video & help** plays or links Snapmaker's video about the code, if its wiki has one (165 of the 413 codes). Otherwise you get the guide or a YouTube
  search, as a QR code.
- **It's fixed** remembers which step worked, and the next card for that code shows it first.
- If a fault follows a part, like a feeder or a cutter, the card offers a swap test. You swap the part between two heads and print again, and next time the
  screen says whether the fault moved with it.
- Help keeps the last 20 codes with the day and time, even after a restart. One that keeps coming back shows once, with a count.

There are some smaller things too:

- Before a filament change or a pause that's in the file, the home page says roughly how long it is until then.
- Controls, Leave a note puts one of five short notes in the top bar for up to three days, such as "The plate needs a clean".
- With the [colour checker](colour-checker.md) pointed at the printer's phone page, the home page tells you when the colour on a head isn't what the printer
  reports, without a computer.
- Now and then the home page shows a short line like "Layer by layer, like slow lasagna." Settings, Screen, Home lines switches that to Facts only.
- Settings, This printer says whether it runs Snapmaker's firmware or the Extended Firmware, which Klipper it has, whether another screen program is running and
  whether Moonraker asks for a key.
- With the phone page switched on, the screen shows a QR code that opens Deja Vu1 on your phone, straight from the printer. That page can switch the touchscreen
  between Deja Vu1 and Snapmaker.

### The readings are the printer's own

Every temperature, position, fan speed and nozzle size comes from the printer. If it doesn't give one, that reading is dim, and one that's older than eight
seconds is marked as old. When the printer refuses a command, the screen says so and stops showing it as on its way. The Wi-Fi bars come from the printer's own
system (`/proc/net/wireless`), every 20 seconds.

## Video on the touchscreen

![Snapmaker's Toolhead Swapping Anomaly video playing on the U1's own screen, with Pause, 10 seconds back and forward, and Close](img/u1/ui-video.jpg)

The screen can play Snapmaker's repair video for an error code while you're standing at the printer, or any YouTube link you send it. This is an extra that
starts switched off, because fetching YouTube videos this way may go against YouTube's terms of service. Turn on Videos on the printer screen under Settings,
Advanced, Optional extras.

For an error, press **Play here** in its video sheet. For any other video, open Printer screen in the app and paste a YouTube link. **Try it on this computer**
fetches a few seconds and shows you a picture from it, so you know that part works. **Play on the printer** starts it on the U1 within a few seconds and lights the
screen up if it was dark.

Your computer does the work. It fetches the video with yt-dlp, turns it into small pictures with FFmpeg and sends them over your network, and the screen plays them
at 480 by 270. There's no sound, but you get English captions where YouTube has them. Below the picture are back 10 s, Pause, forward 10 s, the time and Close, and
a tap on the picture pauses it too. A video won't start during a print, and a print that starts pauses it. If your Wi-Fi is slow, the screen asks for fewer pictures
a second (12, then 8, then 6). If it can't play the video, it says why and offers the QR code.

The Printer screen page says whether this is ready and what you still have to install:

| Computer | yt-dlp | FFmpeg | Deno (yt-dlp needs it for YouTube) |
|---|---|---|---|
| Windows | `winget install yt-dlp` | `winget install --id Gyan.FFmpeg -e` | `winget install DenoLand.Deno` |
| Mac (Homebrew) | `brew install yt-dlp` | `brew install ffmpeg` | `brew install deno` |
| Linux | `python3 -m pip install -U "yt-dlp[default]"` | `sudo apt install ffmpeg` | `curl -fsSL https://deno.land/install.sh \| sh` |

Then press **Check again**, which also finds a program you installed while Deja Vu1 was open. Node.js works instead of Deno if you have it. If the printer never
asks for the pictures, let Python through the computer's firewall for private networks. The screen needs a recent version for this, so press Put it on my printer
again if yours is older.

It plays on a real U1. YouTube refuses the cloud test machine, so the automated check uses the real yt-dlp and FFmpeg on a film served there, at 12 pictures a second.

If you want to film the screen, it can also play a clip of your own (Settings, This printer, Play clip). `python3 tools/make-screen-clip.py my-video.mp4` makes
`screen-clip.dvc` (480x320, 15 pictures a second, needs FFmpeg), and `scp screen-clip.dvc root@PRINTER:/home/lava/printer_data/config/dejavu1/` puts it on the
printer. `python3 -m dvscreen --reel OUT` plays the screen's own pages with a made-up printer into `reel.mp4` and `reel.dvc`.

## Looks

There are ten, under Settings, Look on the printer. They all use the same colours for the same things: green for the highlight and for "fine", amber for "needs a
look" and light red for "stop" or a problem.

- *Enhanced* is the one it starts with. It's Snapmaker's layout with more in it.
- *Light*, *Night* and *High contrast* are the same layout with white cards, dimmed for a bedroom, or in black and white with larger text.
- *Dashboard* shows progress, nozzle and bed as dials like a car's, *Halo* has one big ring, and *Big and simple* is for gloves or for reading from across the room.
- *Timer* turns Home into an oven clock, with digits that roll like a mechanical counter. It shows the time left during a print and the clock the rest of the time.
- *Twin* has the printer itself on Home.
- *Dots* has a field of dots that lean toward your finger and swing back when you let go.

Words have at least 7:1 contrast against their card, and quieter words and status colours 4.5:1.

You can also change one, or make your own:

- **Make it yours** (Settings, Look) lets you pick a highlight colour from seven, and the panels, corners, text size, wall and icons, on top of whichever look is on.
  Undo all puts it back.
- **Mix looks** takes the layout from one look, the colours from a second, the wall from a third and the icons, motion and sound from a fourth. You see a small picture
  before you save it.
- **In the app** (Settings, The printer's screen) you can start from any look and change its 13 colours, the layout (eight to pick from), the wall, the icons, the text
  size, the motion and the sound, and watch a picture of the touchscreen change as you go. The screen's own code draws that picture, so it matches the printer. You can
  keep up to 12 looks, download one as a small file to share, or open one somebody shared. It tells you when text may be hard to read but doesn't stop you.
- **Your own AI can make one.** **Copy instructions for my AI** puts a guide on the clipboard ([screen-look-ai-guide.md](../frontend/screen-look-ai-guide.md)). Paste what
  the AI writes back into the box and press **Show it**. The app forgives small mistakes such as chat words around it, curly quotes, a comma too many or a colour written
  `abc`, checks every value and lists what it changed. **Copy a message back to my AI** makes a reply with those changes in it. Nothing is kept until you press Keep.

When you send a look to the printer, the screen offers it within a few seconds with **Use it** and **Not now**, and nothing changes until you press one.

## Motion and sound

Icons and pages move a little when you change something, and the screen goes back to drawing a few times a second, or not at all, once it's done. That leaves the printer's
processor to the print. While it prints, the nozzle icon lays layers and heating icons shimmer. Settings, Sound and motion sets motion to On, Light or Off.

At start-up you see the U1 slowly swinging from side to side, with a bar under it that only moves when a step is really done: the screen is ready, the printer is found, its
heads and heaters are read, and the firmware is ready. If the printer doesn't answer, the words say so and count the seconds, and after 20 seconds you get the page for a
printer that isn't answering. (The screen has no 3D graphics, so this is 21 pictures of the app's own twin, made by `tools/bake-screen-twin.js` and
`tools/make-screen-twin.py`.)

The U1 has no speaker. Its published configuration has no beeper, and its list of G-code has no `M300`. If you want sound, plug in a USB sound adapter that needs no drivers,
with a small speaker that has its own power. The screen then plays a short tune when a print starts, finishes, needs you or has a problem, when it's nearly done and when a
warm-up reaches its temperature. You can pick the look's own sound or Soft, Bright, Chime, Wood, Retro or Music box, a volume, and quiet nights (a problem still sounds). Settings,
Sound and motion, Speaker and alerts says whether it found a speaker, plays a test and switches each event on or off. It can flash the printer's light too, with or without a speaker.

## Back to Snapmaker's screen

You can have it back whenever you want from Settings, Screen, Snapmaker's screen. You'll need it for the first-time wizard, a firmware update, or anything else only that screen
does. After a restart Deja Vu1 comes back or not, whichever you chose. Holding any corner for 8 seconds does the same, even if the screen has stopped responding.

## What it needs

- You need a Snapmaker U1 on Snapmaker's own firmware with **Root Access** switched on. On the printer that's Settings › Maintenance › Root Access. Snapmaker added it in firmware
  V1.2.0, and you should read the terms it shows before you accept them. You don't need custom firmware or extra packages.
- You need a computer once, to copy the files. Windows 10 or later, macOS and Linux all work, with Python 3 and `ssh` (Windows has an OpenSSH Client under Settings › System ›
  Optional features). If you don't have one, an ssh app on a phone does the same, as described below.
- It takes about 20 MB on the printer, in `/userdata/dejavu1`. That's an 8 MB download from a computer, and the check asks for 50 MB free.

## Install

Open **Printer screen** in the sidebar (on a phone, More › Printer screen). The Overview also offers it once when you connect a U1 for the first time. There are four steps, and each
one ticks itself when it's right:

1. **Find the printer.** The address of the first printer you added is already filled in.
2. **Turn on Root Access on the printer.** The page shows the three taps on the printer's screen.
3. **Screen files on this computer.** This copy of Deja Vu1 has them. If yours is too old, the step names the update to install first and has a button for it.
4. **The printer's password.** Snapmaker's standard one, `snapmaker`, is filled in. Only change it if you changed it on the printer.

Then press **Put it on my printer**. The bar follows the real work, and at the end it tells you what happened. It also says whether the printer will really keep the start-up file through a
restart ("Checked") or only may ("Not sure"). **Only check the printer** runs the checks and changes nothing. The same page has **Back to Snapmaker's screen**, **Snapmaker's screen for
good** and **Take Deja Vu1 off the printer**.

Your password goes to this computer's own `ssh` for that one run. It's never saved, logged or sent back to the page. The buttons only work on the computer that runs Deja Vu1. If its `ssh`
won't take the password that way, the page offers a terminal window that asks for it. Type `snapmaker` there and press Enter, and don't worry that nothing shows while you type. When a step
fails, the page also names this computer's `ssh` program and version, which helps if you send a report.

If you open the same page on the printer itself (`http://<printer>:8000`), it shows which screen is on now and whether Deja Vu1 comes back after a restart. It has buttons to switch
screens, to make it stay or leave, and to give Snapmaker's screen back for good, and it needs no computer for that. On a phone or another computer you see the same state, and you can watch
the screen, pick its look and read its log, but putting it on is done from the computer that runs Deja Vu1. If the printer's page stops answering, there's **Put it back on my printer**.

### By hand

From the Deja Vu1 folder on your computer, with the printer's address:

```
python3 onprinter/install-from-computer.py 192.168.1.60
```

`ssh` asks for the printer's root password once (`snapmaker` for the user `root`, unless you changed it). This is the **try** step, which shows Deja Vu1's screen until the next restart. Before
it switches, the printer checks that it has root, Python 3.7 or later, the screen device, Snapmaker's screen program and 50 MB free. Then it waits up to 40 seconds for the new screen to draw.
If it doesn't, Snapmaker's screen comes back and the window shows the reason and the last lines of the log. To only run the checks:

```
python3 onprinter/install-from-computer.py 192.168.1.60 check
```

When you like the screen:

```
python3 onprinter/install-from-computer.py 192.168.1.60 keep
```

Now it starts after every restart, about 20 seconds after the printer's own start-up. A firmware update removes the start-up file, so run `keep` again after one. `off` gives you Snapmaker's
screen now and after every restart, and keeps Deja Vu1's files for later. On the printer itself, `sh /userdata/dejavu1/onprinter/scripts/install.sh stay` and `leave` only change whether Deja Vu1
starts after a restart. To take everything off the printer:

```
python3 onprinter/install-from-computer.py 192.168.1.60 remove
```

Add `nophone` to any of them to leave the phone page out.

### With only a phone

Install an ssh app on the phone and connect to `root@` and the printer's address, with the password `snapmaker` (unless you changed it). Then paste this one line. It's long, so make sure you get
all of it:

```
python3 -c "import urllib.request as r,zipfile;r.urlretrieve('https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip','/userdata/dv.zip');zipfile.ZipFile('/userdata/dv.zip').extract('onprinter/install-on-printer.py','/tmp/dv')" && python3 /tmp/dv/onprinter/install-on-printer.py --from /userdata/dv.zip try
```

The printer downloads the latest release once (about 90 MB, which it removes afterwards), keeps what it needs and runs the same `try` step. Change the last word to `check`, `keep`, `off` or
`remove` for the others. The printer has to be on the internet with about 110 MB free in `/userdata`. If the download stops halfway, run `rm /userdata/dv.zip` and paste the line again.

## How it keeps the printer safe

- **Nothing on the printer's system is replaced.** The screen program is swapped with two bind mounts, which only live in memory until the next restart. Snapmaker's own supervisor then starts a
  small stand-in instead of its screen program. The stand-in draws and starts nothing, and Deja Vu1's screen runs next to it under its own keeper (`scripts/screen-keeper.sh`).
- **Only one copy ever draws.** The keeper runs one copy at a time, and the screen program takes a lock, so a new copy stops any older one first. Two copies would take turns drawing, which
  looks like the screen flicking between pages. Versions up to 0.20.98 could end up like that.
- **Snapmaker's screen is the fallback.** If Python is missing, if Deja Vu1's screen stops three times within ten minutes, or if you ask for it, the printer runs Snapmaker's screen until the next
  restart.
- **A frozen screen is stopped.** Deja Vu1's screen writes the time into `/tmp/dejavu1-heartbeat` every 5 seconds. If that stops for 90 seconds, the keeper stops the screen and counts it as a
  crash. If the keeper itself isn't running, the stand-in starts Snapmaker's screen within about 20 seconds.
- **A printer that doesn't answer is asked less often**, after 2.5, then 5, then 10 seconds, so a busy printer isn't kept busier.
- **Printing comes first.** The screen only draws when something on it changes, or every 20 seconds, at a lower priority than Klipper. The phone page runs at an even lower one.
- **It sends the same commands Snapmaker's screen sends**, through Moonraker. The printer's own rules still apply, and Deja Vu1 adds none that could stop a print.

## The printer's screen from your computer

Once the printer runs the custom UI, the Printer screen place has a card called **Your printer's screen, from here**.

- **Watch the screen** shows what the U1's touchscreen shows right now. For three minutes after you press it (longer while the card stays open, ten at most per ask), the screen copies what it draws
  into Moonraker's `logs` folder, at most once every 1.5 seconds, as `dejavu1-screen.png` with a note, `dejavu1-screen.json`. If the note stops counting for 12 seconds, the card says the screen stopped
  answering and greys the old picture. **Stop watching**, or leaving the page, ends it.
- **Look on the printer** lists the looks the screen has, and switches to one within a few seconds when you press it.
- **Make or change a look** opens the look maker. **Send and use it now** there sends a look and switches to it in one go.

To do that, Deja Vu1 uploads one small file, `dejavu1/remote.json`, to Moonraker's `config` folder, and the screen looks at it every 2 seconds. It counts the time on the printer's own clock, so it works even if
your computer's clock is wrong. Nothing else on the network can write to Moonraker's `logs` folder. Watch-only mode sends nothing. With demo data on, you see the screen's own drawing of a demo printer.

## If something looks wrong

- **Touch lands in the wrong place.** The settings file is `/home/lava/printer_data/config/dejavu1/screen.json` (Mainsail and Fluidd show this folder as `config`). Set `"swap_xy"`, `"invert_x"` or
  `"invert_y"` to `true`, then restart the printer or run the `try` step again.
- **The screen stays black or shows Snapmaker's screen.** Deja Vu1 handed over on purpose. The reason is the first line of `/tmp/dejavu1-use-stock` on the printer, and the printer's own Printer screen page
  shows it. The log is `/tmp/dejavu1-screen.log` (in memory). A short copy that survives a restart is `dejavu1-screen-keeper.log` in Moonraker's `logs` folder, next to `dejavu1-network.log`, and the screen's own
  list of problems is `screen-trouble.log` in its config folder. A restart tries again.
- **Deja Vu1's screen is gone after a restart.** If you updated the firmware, press **Put it on my printer** again. Otherwise it's the stock firmware, which undoes changes under `/etc` at every restart unless
  there's a marker file, `/oem/.debug`. The community's documentation of the U1's firmware describes it, and the install creates it. "Checked" in the result means the start-up file and the marker are both there.
  With "Not sure", run the install again after one restart. Deja Vu1 never removes the marker itself.
- **An address shows at the bottom left.** The custom UI never does that by itself. The Wi-Fi page and the phone sheet have a **Show address** button, which shows it for 30 seconds. It can come from two other
  places. If it's on a card with "IP :" in the middle of the page, that's Snapmaker's Network page (Settings, Wi-Fi), and Deja Vu1 can't change it. If it's small plain text on the bottom row, it's the printer's text console, which
  writes lines straight onto the screen. Deja Vu1 switches the console off when the printer starts and whenever the screens change over. **install.sh check** says whether the console is drawing and whether it holds an
  address (but not which one).
- **The screen says the printer isn't answering.** It says why (the firmware isn't connected, the printer asks for a login key, there's no reply, or an answer it can't read) and keeps trying. **Try now** asks again,
  and **Snapmaker's screen** gives the screen back.
- **The install window says the screen didn't start.** Snapmaker's screen is already back. The window shows the reason and the log, and `check` shows which part of the printer is missing.
- **The screen stops responding.** Hold any corner for 8 seconds, or wait 90 seconds and it's stopped by itself. Restarting the printer always works too.
- **The screen flicks between pages or replays the start-up by itself.** That's more than one copy drawing, left by version 0.20.98 or older. Switch the printer off at its power switch, wait 10 seconds and switch it on.
  Then update the app and press **Put it on my printer** or **Snapmaker's screen for good**, and either one stops every old copy.
- **Watch the screen says the screen isn't answering.** The printer is showing Snapmaker's screen, or a Deja Vu1 screen that's older than the app. Press **Put it on my printer** to update it, then try again.
- **You want Snapmaker's screen back for good.** Press **Snapmaker's screen for good**, or run the installer with `off` (keeps the files) or `remove` (deletes them). By hand, delete `/etc/init.d/S99dejavu1` and restart.

## Check it on your U1

[Trying it on a U1 in 30 minutes](u1-test-guide.md) goes through every part, in an order where you can undo each step. If something behaves differently on your printer or firmware, please open an issue with a photo of the screen.

## Closest existing projects

Two other open projects also replace the U1's screen program. I wrote this one from scratch in plain Python, without copying any code. What makes it different is that it belongs to the same app you use on your computer: it explains
error codes in plain words on the printer, and the printer can serve the phone page without a computer.
