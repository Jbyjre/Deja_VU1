# Deja Vu1 on the printer's own screen

Deja Vu1 can run on the Snapmaker U1 itself: on its 480 x 320 touchscreen, and as the phone page the printer serves to
any phone or computer on your network. Nothing has to run on a computer afterwards. Deja Vu1's screen stays through
restarts until you give Snapmaker's screen back (or a firmware update removes it); the smaller **Only until the next
restart** button makes a trial that undoes itself.

**Status:** built and tested against stand-ins (a simulated screen, a stand-in screen program and a stand-in printer
state). Earlier versions have run on a real U1, the first of them on firmware 2.2.0, and showed faults: more than one
copy of the screen drawing at once, a screen that did not stay on the printer, and messages that said a computer was
needed. Each cause found is fixed in this release, and those fixes have not been run on a real U1. The parts only a
real printer can confirm are listed under [Not yet checked on a real U1](#not-yet-checked-on-a-real-u1).

## What it gives you

- **Ten looks that share one colour set**, picked on the printer in Settings, Look. Every look uses the same
  functional colours: neutral greys for walls, cards and words, a light green for the highlight and for "fine",
  amber for "needs a look" and a light red for "stop" or a problem. What a look changes is the layout, the panels and
  how bright the greys sit. *Enhanced* (the default) follows the layout of Snapmaker's own screen and adds to it (see
  "The stock layout" below). Light, Night and High contrast use that same layout with their own colours: Light uses white
  cards, Night dims everything for a bedroom and High contrast is black and white with larger text. Every look is flat on
  purpose, like Snapmaker's own screen: plain cards on a plain wall, with no gradients, glow or frosted glass (the earlier
  Glass look is retired: a printer set to it opens Enhanced). *Dots* puts the stock layout on a field of dots that
  lean toward your finger and swing back when you let go (see "Dots that follow your finger"). *Timer* turns Home into
  an oven clock and *Twin* shows the printer itself on Home (see below). Dashboard shows progress, nozzle and bed as
  dials like a car's (amber while heating, green once held, with a mark at the target), Halo shows one big progress
  ring and Big and simple suits gloves and the far side of the room. *Yours* holds the looks you make, mix or have your AI write. Words reach at least 7:1 contrast against
  their card, quieter words and status colours 4.5:1. Each look's tile in Settings is a small drawing of its own
  layout. A printer set to a look from an earlier version (Aurora, Blueprint, Neon, Sunset, Carbon, Workshop or Paper)
  opens the look that replaced it.
- **A top bar that stays true.** The nozzle of the head in use and the bed show their temperatures read from the
  printer; each icon turns amber and moves while it heats. The Wi-Fi bars come from the link quality the printer's
  own system reports (`/proc/net/wireless`), read every 20 seconds, and hide when there is no wireless link.
- **Filament, Temperatures and Calibrate.** Controls opens three sheets, and every button on them sends a real command.
  Filament draws each head's spool in its colour with the material and temperature, Feed loads it
  (`AUTO_FEEDING EXTRUDER=n`) and Use makes that head the one in use (`T0` to `T3`); during a print both wait.
  Temperatures sets each head and the bed in steps of 5 degrees, with PLA, PETG and TPU presets and All off.
  Calibrate runs the bed map (homing first when needed), input shaping and heater tuning for a head or the bed. It
  asks once, says how long each one usually takes, ticks its steps as the printer reports them, and says in words when
  the printer refuses. A test presses every button on every screen and fails on any that does nothing.
- **Lines to smile at.** When the printer is idle or printing, the home page now and then shows a short line ("Layer
  by layer, like slow lasagna."), taking turns with the layer count. Settings, Screen, Home lines picks Fun lines or
  Facts only.
- **Flat panels.** Every panel is a plain card on a plain wall. Older look files that ask for glass or solid panels, or
  for a glow or waves wall, still open and draw flat.
- **Make it yours on the printer.** Settings, Look, Make it yours: a highlight colour from seven, panels, corners,
  text size, the wall and the icons, laid over whichever look is on. Undo all puts the look back. Your own AI is one
  press away from there, with a QR code to the guide.
- **Smooth icons and motion.** Icons are drawn from shapes with soft edges and kept once drawn. When you change tab,
  the pill behind it glides to the new tab while the old page fades out and the new one fades in as it slides; a
  sheet such as Make it yours rises in over a dimmed page. These use quick, decelerating movements of about a quarter
  of a second. The screen draws up to 30 frames a second only while something moves and goes back to a few a second
  (or none) after, so Klipper keeps the printer's processor. Motion Off keeps everything still.
- **Mix looks on the printer.** Settings, Look, Mix looks: take the layout from one look, the colours from a second,
  the wall from a third and the icons, motion and sound from a fourth. A small picture drawn by the screen shows the mix
  before you save it, and the mix keeps the colours of its text and wall together so it stays readable.
- **Looks of your own.** In the app, Settings, The printer's screen: start from any look, change its 13 colours, the
  layout (eight to pick from), the wall, the icons, the text size, the motion and the sound style, and watch a picture of the touchscreen
  change as you go. The picture is drawn by the screen's own code, so it matches the printer. Keep up to 12 looks,
  download one as a small file to share, open a file someone shared, and send a look to the printer. The printer's
  screen asks to use it, and it is also under Settings, Look, with no restart. Contrast notes say when text may be hard to read; they never stop
  a save or a send.
- **Have your own AI make one.** The same card has two buttons for it: **Copy instructions for my AI** puts a guide
  written for an AI ([screen-look-ai-guide.md](../frontend/screen-look-ai-guide.md): the screen's size, every key a look
  file takes, the readability rules and an example) on the clipboard, and a box takes what the AI writes back. Press
  **Show it** and the printer's own drawing code draws the look. The server reads the answer forgivingly (chat words
  or a code fence around it, curly quotes, a comma too many, a colour written `abc`), checks every value the way the
  screen does, and lists in plain words what it changed: a setting the screen does not have, a colour that is not a
  colour, a choice that is not one of the choices, a number out of range, a name that was too long, tunes that cannot
  play. When something needed changing, **Copy a message back to my AI** copies a reply that names each change, so the
  AI can send the file again. Nothing is kept until you press Keep; a half-made look stays in this browser after a
  reload until you keep it or pick another start. A look can carry its own short tunes for the sounds.
- **Drawn icons and small animations.** The buttons and tabs carry icons the screen draws itself. While printing, the
  nozzle lays layers and heating icons shimmer. Settings, Sound and motion sets motion to On, Light or Off, and
  replays the start.
- **A start-up with a real progress bar.** While the screen starts, the app's own 3D twin of the U1 swings slowly from
  side to side. The screen has no 3D graphics, so it plays 21 pictures of the real twin, taken in a browser and set on the screen's flat wall colour
  (`tools/bake-screen-twin.js` takes them, `tools/make-screen-twin.py` packs them into `twin_frames.bin`, 1.1 MB). The
  spools in the pictures carry the demo printer's colours. Under the twin a bar moves only when a real step is done:
  the screen ready, the printer found, its heads and heaters read, and the firmware ready. Each finished step slides
  its quarter in. If the printer does not answer, the words say so and count the seconds; after 20 seconds the screen
  shows its page for a printer that is not answering. Without the picture file the screen draws an older model of the
  printer in plain Python instead.
- **The stock layout.** Enhanced, Light, Night and High contrast share it. Home has a status bar (the head in
  use with its nozzle size and temperature, the bed, the chamber, then the camera, the network and Wi-Fi), a column of
  three square buttons on the left (Control, Settings, Files), a card with the four filament circles and a card with
  a line of words and the Start button. During a print the last card shows the file, the percentage, the time left,
  the bar and Pause and Stop. Every other page has a back arrow. Control has four tabs:
  - *Control*: cards for the heated bed, printing speed, fan speed and the LED strip. A card opens a sheet with
    minus and plus, presets (PLA 60°, PETG 80°, TPU 50° for the bed; the same materials for the nozzle) and Off.
  - *Toolheads*: choose a head, see its nozzle size and temperature, set the temperature, attach it, retract or
    extrude 10 mm at 5 mm a second. The printer refuses a cold extrusion and the screen says so first.
  - *Movement*: steps of 10, 1 or 0.1 mm, a ring of arrows for X and Y, Z up and down, home, and the head's live
    position. An axis the printer has not homed is not moved. During a print the screen asks once before it moves.
  - *More*: Temps, Calibrate, Queue, Leave a note, Phone, Connections (Wi-Fi, network and camera), Help and the
    filament sensor test.
  Filament has a page of its own: tap a spool for a turning drawing of it with Feed, Use and Heat. Loading Mode and
  Unloading Mode let you pick heads and run them. Loading uses the printer's own AUTO_FEEDING. Unloading uses a macro
  the printer lists whose name says UNLOAD and the setting that names the head; when the printer lists none the
  screen says so and points to Snapmaker's screen instead of guessing a command.
- **Dots that follow your finger.** The Dots look draws a field of dots behind every page. A touch pulls the dots near
  it toward the finger, a drag drags them along, and they swing back and settle when you let go, like weights on springs.
  The field is a few hundred points moved by plain arithmetic, redrawn only while a finger is on it or the dots are still
  settling, so it costs nothing when the screen is still. Any look can use it by setting its wall to `dots`.
- **An oven clock.** The Timer look puts big digits on Home: the time left while a print runs, the clock otherwise.
  A digit that changes rolls up like a mechanical counter, with the old number leaving as the new one arrives.
- **The live twin.** After two minutes without a touch during a print (Settings, Screen, Live twin after: 1 minute, 2,
  5 or Never) the screen switches to a drawing of the printer in which the head is where the printer says the head is.
  The screen reads the G-code file the printer is printing (from the printer's own `gcodes` folder, never from a path
  anyone else supplies), lays the layers down as the file position advances, and places the head from the printer's
  live position, so the nozzle sits on the line being drawn. The poll goes from once a second to four times a second
  only while the twin shows. A touch closes it. The Twin look shows the same picture inside Home. Three styles: *Case*
  (the machine as the app's twin draws it), *Open* (the case cut away) and *Drawing* (ink on paper, with the X, Y and Z
  figures, a numbered balloon on each head with its filament colour and a title block). Four angles: corner, front,
  side and top. Drag over the picture to turn it, and the Spin button turns it by itself. While it turns, the print is
  drawn in longer strokes so the turning stays smooth, then in full a moment after you let go. On the full-screen view a
  strip beside the machine looks back through the layers: drag it up and down to see the part as it stood at an earlier
  layer (the number beside it says which and how many there are), and tap **Live**, or leave it for 30 seconds, to follow
  the print again. The strip appears only once the file has been read, and its layers are the file's own heights.
  Nothing here has run on a real U1: the frame rate on the printer's own processor has not been measured.
- **The screen says what the printer does.** A reading older than eight seconds is marked as stale instead of shown as
  current. A command the printer refuses clears the pending state it showed and says so in words. A head that is heating or
  cooling carries a tag with its real temperature and target. The head's position on the Movement page and in the live
  twin comes from the printer's own report of where the head is now, which is not the same as where the queue of moves
  will leave it.
- **Edges without ridges.** Cards, buttons, rings and bars are drawn with smooth, sub-pixel edges, so a rounded corner
  has no staircase and a bar's end is round.
- **Looks that arrive by themselves.** Every four seconds the screen looks in its looks folder. A look file that was not
  there at start-up, or that changed, is checked the way every look is and offered on the screen: its tile, its name,
  a line about it, **Use it** and **Not now**. Nothing changes until a finger says so. This is what happens after
  **Send to the printer** in the app, or after your own AI's look is kept on the printer.
- **Readings that are not made up.** The chamber temperature, fan speed, head position and nozzle size come from the
  printer's own objects. A reading the printer does not give shows dim, and the camera and network icons say what was
  read: a camera set up on the printer, a default route out of its network. Nothing moves on an idle screen; icons move
  only while a heater climbs, a print runs or a page changes.
- **Motion with a bounce.** A pressed button sinks and springs back past its size before it settles. Cards rise into place
  one after another when a page or a tab opens. The highlight on the head list and the step sizes glides to the new row,
  the Control tab's underline and the LED switch overshoot and settle, a home line gives way to the next by sliding, a
  heating head's ring fills with its real temperature and the print's bar carries moving stripes. All of it is flat
  colour, and Settings, Sound and motion set to Off stops all of it.
- **A clip on the screen, for filming.** The printer's screen can play a short video: Settings, This printer, Play clip
  (a touch stops it). The screen has no video decoder, so `python3 tools/make-screen-clip.py my-video.mp4` turns a video
  into `screen-clip.dvc` (480x320, 15 pictures a second; needs ffmpeg), and `scp screen-clip.dvc
  root@PRINTER:/home/lava/printer_data/config/dejavu1/` puts it on the printer. `python3 -m dvscreen --reel OUT` plays the
  screen's own pages against a made-up printer into `reel.mp4` (three times the screen's size, 30 pictures a second, for an
  editor) and `reel.dvc` (for the screen to play).
  With motion Off the model stays still and the home page opens as soon as the steps are done.
- **Sound with a USB speaker.** The U1's published printer configuration has no beeper and its G-code list has no
  `M300`, so plug in a USB sound adapter (one that says it needs no drivers and is powered by USB) with a small speaker
  that has its own power. The screen plays a short tune when a print starts, finishes (a little fanfare), needs you or
  stops with a problem, a heads-up when a print is nearly done, and a chime when a warm-up reaches its temperatures.
  Every tune is made in code from our own notes. Pick the look's own sound or Soft, Bright, Chime, Wood, Retro or Music box,
  a volume, and whether the night stays quiet (a problem still sounds). Settings, Sound and motion, Speaker and alerts
  says whether a speaker was found, checks again after you plug one in, plays a test, and switches each event on or
  off. It can also flash the printer's light on finish, pauses and problems, with or without a speaker.
- **A queue that waits for you.** Open a file while the printer is busy and press Print next. Up to ten files wait in
  Controls, Queue, where you can move one up or take it out. When a print ends, a card offers the next file: press
  Plate's clear, start after taking the print off. Nothing starts by itself.
- **A note for the next person.** Controls, Leave a note puts one of five short notes in the top bar ("The plate needs
  a clean", "Back soon, leave it running") for up to three days.
- **A welcome on the first start.** Three short pages: what the screen is, a look to start with, and the way back to
  Snapmaker's screen (Settings, Screen, Snapmaker's screen, or hold any corner for 8 seconds).
- **A clock face while printing.** When nobody has touched the screen for a while during a print, it dims to a large
  progress ring with the time left, the layer and the heads. Settings, Screen can make it go dark instead.
- **Error codes in plain words.** When the printer raises a code such as `0002-0523-0000-0026`, the screen opens a card
  with what happened, which head and what to do in steps. Video & help (Help on phone for a code with no video) shows a
  QR code for Snapmaker's video about the
  code where its wiki links one (165 of the 413 codes), its guide, or a YouTube search for the code, labelled as a search,
  with buttons to switch between them. The
  codes and steps come from the same table the app uses ([Error codes](error-codes.md)). Help lists the last 20 codes
  with the day and time each was seen, kept after a restart, so a problem from the night is still there in the morning.
  A problem that keeps coming back shows once, with how many times it was seen.
- **Any YouTube video on the printer's own screen.** With Videos on the printer screen turned on (Settings, Advanced,
  Optional extras), open Printer screen in Deja Vu1 and paste a YouTube link. **Try it on this computer** fetches a few
  seconds and shows you a picture from the video, so you know that this side works. **Play on the printer** starts the
  video on the U1 within a few seconds, lights the screen up if it was dark, and says it is playing once the printer has
  asked for the pictures. Close brings back what was on the screen. The screen needs this version first (Put it on my
  printer again). If the printer never asks, let Python through the computer's firewall for private networks.
- **Play here: the error's video on the printer's own screen.** With the optional extra Videos on the printer screen
  turned on (Settings, Advanced, Optional extras), the video sheet also offers **Play here**. Deja Vu1 on your computer
  fetches Snapmaker's video for that code with yt-dlp, turns it into small pictures with FFmpeg and sends them over your
  network; the screen plays them at 480 by 270 with English captions where YouTube has them, and no sound.
  The bar under the picture has back 10 s, Pause, forward 10 s, the time and Close; a tap on the
  picture pauses too. A video does not start while the printer prints, and a print that starts pauses it. When Wi-Fi is
  slow the screen asks for fewer pictures a second (12, then 8, then 6). If the video cannot play, the screen says why
  and offers the QR code instead. The Printer screen page
  on the computer says whether it is ready and what to install:

  | Computer | yt-dlp | FFmpeg | Deno (yt-dlp needs it for YouTube) |
  |---|---|---|---|
  | Windows | `winget install yt-dlp` | `winget install --id Gyan.FFmpeg -e` | `winget install DenoLand.Deno` |
  | Mac (Homebrew) | `brew install yt-dlp` | `brew install ffmpeg` | `brew install deno` |
  | Linux | `python3 -m pip install -U "yt-dlp[default]"` | `sudo apt install ffmpeg` | `curl -fsSL https://deno.land/install.sh \| sh` |

  Then press **Check again**: it also finds a program installed while Deja Vu1 was open.
  Node.js works in place of Deno when it is installed. Fetching YouTube videos this way may go against YouTube's terms
  of service, which is why the extra starts off. Tested in the cloud test
  machine with the real yt-dlp and FFmpeg on a film served there (YouTube refuses that machine) and the screen's own
  program, 12 pictures a second; not yet with YouTube itself or on a real U1.
  Messages that come with no code ("Timer too close", "Move out of range" and nine more) get the same kind of card,
  with the page each one's steps come from. After a shutdown, the card has a Restart firmware button, the usual way
  back; if the printer refuses, the screen says so in its words.
- **When the print stops for you.** Before a filament change or a pause the file asks for, the home page says roughly how
  long until it, and a pause shows what to do in a card you can hide.
- **Print from the screen.** Files lists what is on the printer, newest first, with time, grams and colours read
  from files made by Snapmaker Orca, OrcaSlicer, Bambu Studio, PrusaSlicer, SuperSlicer or Cura, and the slicer's
  picture when it saved one. A `.gcode.3mf` plate project asks which plate to print and unpacks only that one. A file
  sliced for another printer gets a note, never a block. A note
  about the file, such as a colour that differs from the loaded spool, is shown and never stops the print. A file's
  sheet says when it would finish if you start it now, and says so plainly when that is between 11 PM and 7 AM.
- **Find which part is at fault.** After a fault that follows a part (a feeder, a cutter), the card offers a swap
  test: swap the part between two heads, print again, and next time the screen says whether the fault moved with the
  part or stayed with the head. **It's fixed** remembers which step worked, and the next card for that code shows it
  first.
- **Firmware and colour checker.** Settings, This printer says whether the printer runs Snapmaker's firmware or the
  Extended Firmware, which Klipper it has, whether another screen program is running and whether Moonraker asks for a
  key. With the [colour checker](colour-checker.md) pointed at the printer's phone page, the home page says when the
  colour it measured on a head differs from the colour the printer reports, with no computer switched on.
- **Controls** for the light, pause, resume, cancel (with a confirm step), speed, homing and heating.
- **Your phone without a computer.** With the phone page switched on, the printer runs Deja Vu1's dashboard itself.
  The screen shows a QR code to open it. The phone page can switch the touchscreen between Deja Vu1 and Snapmaker.
- **Snapmaker's screen whenever you want it**, from Settings on the printer: for calibration, the first-time wizard,
  a firmware update or anything else only Snapmaker's screen does. A restart brings Deja Vu1 back, or not, as you chose.
  Holding any corner for 8 seconds does the same, even when the screen has stopped responding.

## What it needs

- A Snapmaker U1 on Snapmaker's own firmware with **Root Access** switched on: on the printer, Settings › Maintenance ›
  Root Access. Snapmaker added it in firmware V1.2.0; read the terms that screen shows before you accept them. No
  custom firmware and no extra packages are needed.
- A computer once, to copy the files: Windows 10 or later, macOS or Linux, with Python 3 and `ssh` (Windows has an
  OpenSSH Client under Settings › System › Optional features). Without a computer, an ssh app on a phone does the same
  ("With only a phone" below).
- About 20 MB on the printer, in `/userdata/dejavu1` (an 8 MB download from a computer; the check asks for 50 MB free).

## Install

**From the app, in four steps:** open **Printer screen** in the sidebar (on a phone, More › Printer screen). When a U1
is connected for the first time, the Overview also offers it once. The page shows four steps, each with a tick it
checks by itself every few seconds:

1. **Find the printer:** the address of the first printer you added is filled in, and the tick turns green when the
   printer answers there.
2. **Turn on Root Access on the printer:** the three taps on the printer's screen are written out; the tick turns green
   when the printer's `ssh` answers.
3. **Screen files on this computer:** this copy of Deja Vu1 has them. If an old copy lacks them, the step names the
   update to install first, with a button that opens it.
4. **The printer's password:** Snapmaker's standard root password, `snapmaker`, is filled in. Change it only if you
   changed it on the printer.

Then press **Put it on my printer**. That puts Deja Vu1's screen on the printer and keeps it there: it starts again
after every restart, until a firmware update removes the start-up file (the page says so and offers the button again).
**Only until the next restart** is the smaller button for a trial that undoes itself at the next restart. The bar
follows the real work (the files the printer took, then each step the printer reports), and the result says what
happened in words, with **Back to Snapmaker's screen** if you want it. After a keep, the result says whether the printer
will really keep the start-up file through a restart ("Checked") or only may ("Not sure"). **Only check the printer**
runs the printer's checks and changes nothing. The same page keeps **Snapmaker's screen for good** and **Take Deja Vu1
off the printer**, and says how to get Snapmaker's screen back on the printer itself.

**Opened on the printer itself** (the phone page the install starts, `http://<printer>:8000`), the same place shows **The
printer's own screen** in place of the steps: what is on show now, whether Deja Vu1's screen comes back after a restart,
and buttons to switch to either screen, to make it stay or leave, and to give Snapmaker's screen back for good. Nothing
there asks for a computer, because the printer already holds the files. It also shows what the screen last wrote down
about itself, and the reason when it handed the screen back. **Opened on a phone or another computer,** the page shows
the same state and says plainly that putting the screen on is done from the computer Deja Vu1 runs on (the printer's
password is typed there), while watching the screen, picking its look and reading its log work from anywhere. If the
screen was put on from the computer but the printer's page no longer answers, the page says so and offers **Put it back
on my printer**.

The password is typed on that page and handed to this computer's own `ssh` for that one run. It is never saved, logged
or sent back to the page. The buttons work only on the computer Deja Vu1 runs on. Where this computer's `ssh` does not
take the password that way, the page offers a terminal window that runs the installer below, where `ssh` asks for the
password itself: type `snapmaker` there and press Enter (nothing shows while you type). When a step fails, the page also
names this computer's `ssh` program and its version, so a report says which one refused the password. Windows needs the OpenSSH Client (Settings › System › Optional features); the page says so when it is
missing.

**By hand**, from the Deja Vu1 folder on your computer, with the printer's address:

```
python3 onprinter/install-from-computer.py 192.168.1.60
```

`ssh` asks for the printer's root password once: Snapmaker's standard one is `snapmaker`, for the user `root`. This is the **try** step: Deja Vu1's
screen until the next restart. Before switching, the printer checks it has root, Python 3.7 or later, the screen device,
Snapmaker's screen program and 50 MB free; after switching, it waits up to 40 seconds for the new screen to draw. If it
doesn't, Snapmaker's screen comes back at once and the window shows the reason and the last lines of the screen's log.
To run those checks alone, changing nothing and copying nothing:

```
python3 onprinter/install-from-computer.py 192.168.1.60 check
```

When you like the screen:

```
python3 onprinter/install-from-computer.py 192.168.1.60 keep
```

and it starts after every restart, about 20 seconds after the printer's own start-up. A firmware update removes the
start-up file again; run `keep` once more afterwards. For Snapmaker's screen now and after every restart, with Deja
Vu1's files kept for next time, use `off`. On the printer itself, `sh /userdata/dejavu1/onprinter/scripts/install.sh stay`
and `leave` change only whether Deja Vu1 starts after a restart and leave the screen on show alone (the printer's own
page uses them). To take everything off the printer:

```
python3 onprinter/install-from-computer.py 192.168.1.60 remove
```

Add `nophone` to any of them to leave the phone page out.

**With only a phone.** Install any ssh app on the phone, connect to `root@` and the printer's address with the
password `snapmaker` (unless you changed it), and paste this one line (it is long; paste it whole):

```
python3 -c "import urllib.request as r,zipfile;r.urlretrieve('https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip','/userdata/dv.zip');zipfile.ZipFile('/userdata/dv.zip').extract('onprinter/install-on-printer.py','/tmp/dv')" && python3 /tmp/dv/onprinter/install-on-printer.py --from /userdata/dv.zip try
```

The printer downloads the latest release once (about 90 MB, removed again afterwards), keeps only what it needs and
runs the same `try` step. Change the last word to `check`, `keep`, `off` or `remove` for the other steps. It needs the
printer on the internet, about 110 MB free in `/userdata` while it runs, and works from the first release that
includes the printer screen. If the download stops halfway, run `rm /userdata/dv.zip` and paste the line again.

## How it keeps the printer safe

- **Nothing on the printer's system is replaced.** The screen program is swapped with two bind mounts, which live in
  memory until the next restart. Snapmaker's own supervisor then starts a small stand-in where it would start its own
  screen program. The stand-in draws nothing and starts nothing: Deja Vu1's screen runs beside it under its own keeper
  (`scripts/screen-keeper.sh`).
- **Only one copy of Deja Vu1's screen ever draws.** The keeper runs one copy at a time, a second keeper stops at once,
  and the screen program itself takes a lock: a new copy stops any older one before it draws. A copy whose keeper has
  gone stops by itself. Two copies drawing into the same screen take turns frame by frame, which looks like the screen
  flicking between pages and replaying the start-up; versions up to 0.20.98 could get there when the supervisor
  stopped its screen program hard. Switching on again, or Back to Snapmaker's screen, stops every copy an older
  version left running.
- **Snapmaker's screen is the fallback.** If Python is missing, if Deja Vu1's screen stops three times within ten
  minutes, or if you ask for it, the printer runs Snapmaker's screen until the next restart.
- **A screen that freezes is stopped.** Deja Vu1's screen writes the time into `/tmp/dejavu1-heartbeat` every 5
  seconds. If that goes quiet for 90 seconds, the keeper stops the screen and counts it as a crash, so a frozen screen
  turns into Snapmaker's screen after three tries at most. If the keeper itself isn't running, the stand-in starts
  Snapmaker's screen within about 20 seconds.
- **A printer that doesn't answer is asked less often.** When Moonraker misses an answer, the screen waits 2.5, then 5,
  then 10 seconds before it asks again, so a busy or restarting printer isn't kept busier. The first answer brings the
  usual pace back.
- **Holding any corner for 8 seconds gives Snapmaker's screen back.** Any corner, so it still works when touch is set up
  the wrong way round and no button can be reached. After 3 seconds the screen says to keep holding.
- **Printing comes first.** The screen draws only when something it shows changes (or every 20 seconds), at a lower
  priority than Klipper. The phone page runs at an even lower priority. Neither touches the print's own processes.
- **No extra checks.** The screen sends the same commands Snapmaker's screen sends through Moonraker. The printer's own
  rules still apply; Deja Vu1 adds none of its own that can stop a print.

## The printer's screen from your computer

The Printer screen place has a card, **Your printer's screen, from here**, for a printer that already runs Deja Vu1's
screen:

- **Watch the screen** shows what the U1's touch screen shows right now. The picture comes from the printer itself:
  for three minutes after you press it (asked again while the card stays open, ten minutes at most per ask), the
  screen copies what it draws, at most once every 1.5 seconds, to `dejavu1-screen.png` in Moonraker's `logs` folder,
  with a small note, `dejavu1-screen.json`, beside it. Deja Vu1 reads both through Moonraker. The note has a count that
  goes up every 3 seconds; when it stops moving for 12 seconds, the card says the screen stopped answering and greys
  the old picture instead of calling it live. **Stop watching**, or leaving the place, ends the copying.
- **Look on the printer** lists the looks the screen has, the built-in ones and your own. Press one and the screen
  switches to it within a few seconds and says on the screen that Deja Vu1 switched it. A look file that was already
  there when the screen started never switches anything by itself.
- **Make or change a look** opens the look maker in Settings, Look. **Send and use it now** there sends a look and
  switches the screen to it in one go, then opens the live picture.

How it reaches the printer: Deja Vu1 uploads one small file, `dejavu1/remote.json`, to Moonraker's `config` folder,
the same way it sends a look. The screen looks at that file every 2 seconds, and counts the three minutes on the
printer's own clock from the time the file was written, so a computer with a wrong clock still works. Moonraker's
`logs` folder is read-only to everything on the network, and nothing is written there unless someone asked in the last
few minutes. Watch-only mode sends nothing. With demo data on, the picture is the screen's own drawing of a demo
printer, and nothing is sent anywhere.

## If something looks wrong

- **Touch lands in the wrong place.** The screen's settings file is
  `/home/lava/printer_data/config/dejavu1/screen.json` (Mainsail and Fluidd show this folder as `config`). Set
  `"swap_xy"`, `"invert_x"` or `"invert_y"` to `true`, then restart the printer or run the installer's `try` step again.
- **The screen stays black or shows Snapmaker's screen.** Deja Vu1 handed over on purpose. The reason is the first line
  of `/tmp/dejavu1-use-stock` on the printer, and the printer's own Printer screen page shows it; after three stops in
  ten minutes it also says the last thing the screen wrote down about itself. The log is `/tmp/dejavu1-screen.log`
  (kept in memory), and a short copy that survives a restart is `dejavu1-screen-keeper.log` in Moonraker's `logs` folder
  next to `dejavu1-network.log`. The screen's own list of problems is `screen-trouble.log` in its config folder. A restart
  tries again.
- **Deja Vu1's screen is gone after a restart.** A firmware update re-flashes the printer and removes the start-up file:
  press **Put it on my printer** again. Otherwise, the printer's stock firmware undoes changes under `/etc` at every
  restart unless a marker file, `/oem/.debug`, exists, which community documentation for the U1's firmware describes and
  which the install creates. After **Put it on my printer** the result says "Checked" when the start-up file and the
  marker are both in place, and "Not sure" when the printer may not keep it; run the install again after one restart to
  see. Deja Vu1 never removes the marker itself.
- **An address shows at the bottom left.** Deja Vu1's screen never writes the printer's address by itself: the Wi-Fi page
  and the phone sheet have a **Show address** button that shows it for 30 seconds. Two other things can put an address on
  the printer's screen. Snapmaker's own guide shows its Network page (Settings, Wi-Fi) with "IP :" under the Wi-Fi you are
  connected to, on a card in the middle of the page: that page is Snapmaker's, so Deja Vu1 can't change it. The other is
  the printer's text console, which writes short lines such as the address a router just handed out straight onto the
  screen, on the bottom row at the left. A screen program normally redraws only the parts that change, so such a line stays
  until something changes that corner. Deja Vu1 switches the console off when the printer starts, when its screen starts,
  when its screen stops and when Snapmaker's screen comes back, and it stays off until the next restart; a line already on
  the screen should go when Snapmaker's screen next draws itself in full. **install.sh check** says in one line whether the
  console is drawing and whether it holds an address (never the address itself). If an address still shows, a photo of the
  screen tells which of the two it is: small plain text on the bottom row is the console, a card with "IP :" is Snapmaker's
  page.
- **The screen says the printer isn't answering.** It says why in words (the firmware isn't connected, the printer asks
  for a login key, no reply, an answer it cannot read) and keeps trying by itself. **Try now** asks again at once and
  **Snapmaker's screen** hands the screen back. None of these pages needs a computer: Moonraker runs on the printer.
- **The install window says the screen didn't start.** Snapmaker's screen is already back. The window shows the
  reason and the log lines; `check` shows which part of the printer is missing.
- **The screen stops responding.** Hold any corner for 8 seconds, or wait: after 90 seconds without a heartbeat it is
  stopped by itself. Restarting the printer always works too.
- **The screen flicks between pages or replays the start-up by itself.** More than one copy of Deja Vu1's screen is
  drawing, left by version 0.20.98 or older. Switch the printer off at its power switch, wait 10 seconds and switch it
  on: Snapmaker's screen comes back, and Deja Vu1's screen too after about half a minute if it was kept on. Then update
  the app, and press **Put it on my printer** or **Snapmaker's screen for good** on the Printer screen place: either one
  stops every old copy.
- **Watch the screen says the screen isn't answering.** The printer is showing Snapmaker's screen, or a Deja Vu1
  screen older than the app (released before the screen could be watched). Press **Put it on my printer** to bring the screen up to date, then watch again.
- **You want Snapmaker's screen back for good.** Press **Snapmaker's screen for good** or run the installer with
  `off` (files kept) or `remove` (files deleted). By hand, delete `/etc/init.d/S99dejavu1` and restart.

## Not yet checked on a real U1

[Trying it on a real U1 in 30 minutes](u1-test-guide.md) walks through each of these in an order where every
step can be undone.

- Sending a look through Moonraker's file upload into `config/dejavu1/looks` (checked against a stand-in Moonraker).
  If the printer's settings folder is read-only to Moonraker, the app says so in words; copy the file there by hand.
- The one-press install window on Windows and macOS (it was tested on Linux and with the window launch faked).
- Watching the screen and picking its look from the computer: that Moonraker on the U1 has a `logs` folder and serves
  files from it, that copying the picture costs little on the printer's processor (about 2 ms on a computer for a
  480 x 320 picture), and that the U1's Moonraker doesn't announce each change to that folder to every screen and app
  that listens. Checked with a stand-in Moonraker and the screen's real main loop with a stand-in display.

- That `/dev/fb0` draws once Snapmaker's screen program has stopped, and that touch is the right way round.
- That the supervisor starts the swapped program again by itself, and that Root Access is still on firmware 2.1.2.
- That the start-up file runs after a restart with Root Access kept on.
- The phone-only install line: that the printer reaches GitHub and trusts its certificate (if it doesn't, Python
  stops with a certificate error and nothing is changed; use a computer instead).
- The heartbeat watchdog, the corner hold, the one-copy rule and the install's checks on the printer itself (each is
  tested on a computer with the printer's scripts and a stand-in screen; the switch on, hard restarts and the way back
  also run on a made-up printer where a loop plays the supervisor).
- Sound through a USB speaker on the printer (the tunes are written as WAV files and played with `aplay`, checked
  with a stand-in player).
- That the animations keep the screen smooth on the printer's processor (Light or Off motion is there if they don't).
- How fast the start-up pictures open on the printer's processor (a picture is 450 KB once opened and takes about a
  millisecond to copy to the screen on a computer; the swing opens one at a time and keeps six).
- What each of the three square buttons on Snapmaker's home screen opens. No page found them one by one, so Enhanced
  uses Control, Settings and Files (`HOME_TILES` in `ui_stock.py` changes it in one line).
- That the printer's chamber sensor name matches (`chamber`, `cavity` or `enclosure` in a `temperature_sensor`), that
  it lists a camera at `/server/webcams/list`, and that it lists an unload macro for Unloading Mode.
- That the Wi-Fi bars read the printer's wireless link from `/proc/net/wireless`, and that Feed, Use, the presets and
  the calibrations behave on a real U1 as they do with the stand-in printer.
- How much processor time and memory the screen and the phone page use on the printer (about 46 MB for the phone page
  on a computer).

## Closest existing projects

Two open projects already replace the U1's screen program. Deja Vu1's screen is written from scratch in plain Python
with no copied code, and differs in what it is for: it is the same app as the dashboard, it explains error codes in
plain words on the printer, and it runs the phone dashboard from the printer with no computer.
