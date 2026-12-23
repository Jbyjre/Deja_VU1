# Testing Deja Vu1 on your own U1

I've tested Deja Vu1 on one real Snapmaker U1 with stock firmware ([what was tested](testing.md)). Yours is on another network with other filaments, so it can show problems mine didn't. If you'd like to help find them, this page is for you.

You install Deja Vu1, switch on Tester mode and use it like you would anyway. The app keeps a report of how it behaved. When you feel like it, you answer some questions, read the report and attach one file to a GitHub bug report. There's no schedule.

## Before you start

- **Tester mode is off until you switch it on**, in **Settings › Tester mode**, and nothing else turns it on. (If an older tester build had switched it on by itself, it starts switched off again.) It works in the background and adds no buttons to other screens. Everything it notes stays on your computer, and Deja Vu1 can't send it anywhere. You'd have to save it and attach it to a bug report yourself. Below you can read [what it records](#what-tester-mode-records) and [what it never records](#what-it-never-records).
- **The app works the same as always.** Recording only watches.
- **Nothing is installed on the printer.** Deja Vu1 runs on your computer and talks to the printer's Moonraker over your network, like Fluidd or Mainsail does.
- **You can stay in Watch-only mode.** Switch it on under **Settings › Printers & connection › Watch-only mode** (or start with `DEJAVU_WATCH_ONLY=1`), and Deja Vu1 refuses every command to the printer. Readings, the camera and Halt (the stop button) still work, and the report lists what was refused.
- **Confirm Print checks a file before it starts.** It warns you if the file goes off the bed, wants a toolhead the U1 doesn't have, or doesn't match the filament the printer reports. You can still press **Print anyway**. For your first print, pick something small that you don't mind losing, and stay near the machine.

## Install it

You need a computer on the same network as the U1 with Python 3.8 or newer. If you don't have it, get it from [python.org](https://www.python.org/downloads/), and on Windows let the installer add Python to PATH.

1. Download **Deja_VU1.zip** from the [newest release](https://github.com/Jbyjre/Deja_VU1/releases/latest).
2. Extract it to a folder in your Documents, and keep that folder. Your settings and the tester record are in it, in `backend/data/`.
3. Double-click **start-windows.bat**, **start-mac.command** or **start-linux.sh**. If your Mac or Linux computer opens the file as text, open Terminal in the folder and run `python3 start.py`.
4. Your browser opens the dashboard at `http://localhost:8000`.

[Getting started](getting-started.md) has the same steps in more detail, and commands to paste if you prefer that.

Then open **Printer**, choose **All printers**, press **Find printers**, pick your U1 and press **Test and connect**. If nothing turns up, type its address, usually `http://<printer address>:7125`.

## Using it

1. Setup opens by itself the first time. Go through it or skip it, whichever you'd normally do, because the report notes how that went.
2. Use Deja Vu1 like you would anyway. If something looks wrong, feels slow or confuses you, remember it for the questions (question 19 asks for exactly that).
3. Answer the questions whenever you like. Open **Settings › Tester mode** and press **Answer the questions**. You can do a few, leave and come back later.
4. When you're ready, read the report and save it. The last step of the questions does that, and so does **Save tester report** in Settings. You can save it again later.

If you quit Deja Vu1 and start it again, everything carries on where it was.

## The questions

There are 22, in nine short sections: your setup, the first run, speed, watching the printer, printing, files and slicing, filament and care, phone and AI, and overall. They ask for what a report can't know, like what you expected, what confused you, whether the figures matched your printer and whether you'd trust the app.

- You can skip any question, and your answers are saved as you type.
- Only the two about your phone and the AI assistant (16 and 17) are optional, so they have a **Didn't try it** button. If you didn't try something in the others, just say so in a few words.
- Next to some questions you see what the app recorded ("the printer connected 2 times"), so you can check your memory. If it already knows the answer (your firmware, computer, browser or slicing engine), press **Use this**.
- Please write the answers yourself, without an AI, and leave out your network's name and the printer's address.

Your answers go into the report next to what the app recorded. If you got a message inviting you, it has the same 22 questions, and you can answer there instead.

## What to try

If you want a list, work through this one and skip what doesn't fit your setup. Skipping is fine, because the report shows which features nobody opened.

1. **Overview.** Does the printer show as connected within a few seconds? Do **Needs you**, the temperatures and the progress match the touchscreen?
2. **Printer.** Do the four heads (T0 to T3) show the right temperatures, colours and materials? Does the 3D twin follow the real print? Do you see the camera?
3. **Files.** Add a small sliced file, open it and press **Print**. Read the Confirm Print summary before you press Start.
4. **During the print.** Pause and resume once. Both should say "confirmed by the printer". Put two or three small objects on one plate, then skip one.
5. **When it finishes.** Deja Vu1 should notice by itself, and the print should be in the history with the right grams.
6. **Slice** and **Files → converter.** Slice a model if you have Snapmaker Orca or OrcaSlicer. Convert a project from MakerWorld, Printables, Bambu Studio or PrusaSlicer and open the result in Snapmaker Orca.
7. **Queue, Filament, Maintenance.** Queue a print. Add a spool, or import yours from Spoolman. Look at the maintenance tasks and when they're due.
8. **Phone and away from home.** Open Deja Vu1 on your phone with the QR code in **Settings**. Try **Away from home** if you use Tailscale.
9. **AI.** If you use the assistant, ask it something. Try print watch or print doctor.
10. **Settings.** Switch a few things on and off. If Deja Vu1 offers an update, let it install.

## What Tester mode records

- **Your setup:** the Deja Vu1 version, your operating system and its version, Python, your browser, your screen size, the processor cores and memory the browser reports, the firmware and software versions your U1 reports, how many printers you added, which features are on, watch-only mode, your look, light or dark, your language, and your slicing engine and its version.
- **When you used it:** each time you opened the app, for how long, and whether it was on a desk or phone screen.
- **Where you went:** every screen you opened, in order, how long you stayed and what you pressed to get there.
- **What you pressed:** every button, link, tab or switch, by its id or action word. For each press it notes how you made it (mouse, touch, pen or keyboard), which mouse button, whether it was a double press, which modifier keys you held, roughly where it landed, how long you paused before it, how long until the screen changed and, if it sent a request, until that finished.
- **What you changed:** switches, sliders and choices in lists (the new setting or its place in the list, never typed words), and keyboard shortcuts such as Ctrl + K.
- **Setup and the quick tour:** each step, how long you stayed and whether you skipped, finished or closed it.
- **Anything slow:** a press that took over a second to show a change, a request over two seconds, every time the browser froze for over 0.2 seconds, and every request the server took over 1.5 seconds to answer. If many requests waited at the same moment, the report counts that as one stall and says what the server was doing.
- **Requests to Deja Vu1's own server:** the route without its query, the method, the answer and the time. Routine background reads that worked are added up in five-minute groups. Every other request, and every one that failed or was slow, is recorded by itself.
- **Every error:** in the browser (with the control you pressed just before, your last ten actions, the lines of code and what the printer was doing), on the server, in the browser's error log, a picture or file that failed to load, something the browser blocked, and every error message the app showed.
- **Speed:** how fast the app opens, how much memory the page and the server use, and when the connection to the server dropped.
- **The printer:** when it connected, dropped and reconnected, every command that was refused with the words the app showed, how long the printer took to confirm Pause, Resume and Cancel, and how each print started, finished, failed or was cancelled.
- **Confirm Print:** every check, the reasons it gave and whether you went on to print.
- **Slices and conversions:** the engine, its version, how long it took and whether it worked. If a slice fails, also the exit code, the report for help and everything the engine printed, with private text hidden. For a conversion, where the project came from, its plates, colours and warnings.
- **3D speed:** how many frames per second the 3D twin and the G-code preview drew, and how large the model was.
- **Which main features you tried, and every update** Deja Vu1 installed: from which version to which, and whether it worked.
- **Your answers to the questions.** That's the only place your own typing is kept. (Notes from the note button in earlier versions stay in the report until you delete the tester data.)

## What it never records

- File names or what's in your models. A file shows as "file 3, .3mf, 2.4 MB".
- Camera pictures or time-lapse frames.
- IP addresses, host names or printer serial numbers.
- Wi-Fi names, API keys or AI sign-ins.
- AI chat text.
- Anything you type into a field, except your own notes and answers.
- What's in the printer's G-code.

Text that looks like an IP address, a key, a password, a Wi-Fi name, a serial number, a file name or a folder with your user name in it (`/Users/<name>/`, `C:\Users\<name>\`) is replaced with a marker such as `<ip>` before anything is written, and again when the report is built. It looks for patterns, so it can miss something unusual, like a network name in a note without a label. That's why you can read everything before you send it.

Nothing leaves your computer by itself. There's no Deja Vu1 server that could receive a report.

## Read it, save it, send it

1. Press **View report** in **Settings › Tester mode** (or on the last step of the questions). It opens inside the app and is the same page the saved file has.
2. Save it with **Save my tester report** on the last step, or **Save tester report** in Settings. Your browser downloads `deja-vu1-tester-report-YYYY-MM-DD.zip`.
3. Open a [bug report on GitHub](https://github.com/Jbyjre/Deja_VU1/issues/new?template=bug_report.yml), say what went wrong and attach the zip. GitHub takes a .zip up to 25 MB. If yours is bigger, attach `findings.md` from inside the zip. A message on the Snapmaker forum works too. Nobody else can see the report until you post it.

The zip has five files:

| File | What it is |
|---|---|
| `report.html` | The report. It opens in any browser without internet and runs no scripts. First come the counts (time used, presses, errors, slow spots, page freezes, server stalls) and a **Fix first** list of at most ten faults in Deja Vu1 itself, each with what happened, how often, the screen, your last presses before it and where to look in the code. Things around the app (the printer off, the network down) are listed apart. Then come the rest by part of the app, your answers, your notes and the details. |
| `findings.md` | The same fix-first list as plain text. |
| `report.json` | The same numbers as data, so reports from several testers can be combined. |
| `events.jsonl` | The raw record, one event per line, with private text already replaced. You can check it in any text editor. |
| `README.txt` | What each file is. |

If the record grows past 20 MB, Deja Vu1 adds up the oldest routine events (presses that weren't slow, background requests that worked, screen visits) into one line per day and control. It keeps every error, every slow action, every note and everything about the printer, and the report says how many events it added up.

To remove everything Tester mode recorded, your answers too, press **Delete tester data**.

## What has been checked

Tester mode has run on a Windows computer with a real U1 (a report from 16 December 2026), and in Chromium on Linux against a stand-in printer. That covered the setup and the tour, every screen, presses of every kind, a print, errors made on purpose, the questions and both ways of saving the report. If something doesn't work on your computer, please tell me about that too.

[Real printer notes](real-printer.md) says how Deja Vu1 talks to a U1.
