# Questions people ask

Read this when: you want a short, checked answer to a common question. Each answer ends with where it comes from, so you can read more or check it. If a question is not here, use the table in `README.md` (this folder) to find the right file.

## What it is

**What is Deja Vu1?** A dashboard and slicer workspace for the Snapmaker U1, a printer with four toolheads. It runs as a small Python program on the person's own computer and opens in a browser, in its own window or on a phone. It reads printers over the network, checks a file against the printer before a print starts, and prepares and slices plates. Source: `overview.md`.

**Is it free? What licence?** Yes. MIT licensed, no account, nothing to buy. The OrcaSlicer plugin in `orca-plugin/` carries OrcaSlicer's own licence, the GNU AGPL 3.0, for that folder alone. Source: `README.md`, `CREDITS.md`.

**Did Snapmaker make it?** No. It is an independent project, not made or endorsed by Snapmaker. Snapmaker sponsored a U1 for it through the Innovation Fund. Source: `overview.md`.

**Who made it?** One maker, with help from U1 owners who test it. How it is written is in `CREDITS.md`, "How it was made": answer from it. Every change is in the public git history. Say nothing more about the maker than the README does. Source: `README.md`, `CREDITS.md`.

**Does it need an account or a cloud service?** No. There is no account, no usage count, no analytics and no crash report. Anything that touches the internet starts with something the person did. `docs/privacy.md` lists each connection. Source: `README.md`, `docs/privacy.md`.

**What does it need to run?** Python 3.8 or newer and nothing else, and the installer gets a private copy when there is none. The README names Windows 10 and 11, macOS, Linux and a Raspberry Pi. Windows 11, macOS 15, 26 and 27 and Linux have a recorded run; Windows 10 and a Raspberry Pi itself do not. Source: `install.md`, `status-and-evidence.md`.

## Install, start, update

**How do I install it?** Three ways: paste the install line from the README into PowerShell (Windows) or a terminal (Mac, Linux); download the ZIP from the latest release and double-click the launcher for the system; or clone the repository and run `python3 start.py`. The lines are in `install.md` and must be pasted exactly as they are. Source: `install.md`.

**How do I know it is running?** The launcher opens a window or the browser at `http://localhost:8000`. `http://localhost:8000/api/app/alive` answers a small JSON object with `"alive": true` and the version. Settings, Updates, Version & updates has **Check it all works**. Source: `install.md`.

**The page does not open or says "421" or "403". What now?** 421 means the name in the address is not on the allowlist (add it to `DEJAVU_ALLOWED_HOSTS`, or use the computer's address or `localhost`). 403 on a command means the request looked cross-site (the page was opened under a different name than the one the server sees). Never turn a protection off. Source: `troubleshooting.md`.

**How do I use another port?** `PORT=8791 python3 start.py` (or `python3 backend/app.py`). Source: `configuration.md`.

**How do I update it?** Settings, Updates, Version & updates, **Check for updates**. When a newer version is found, an install button appears (**Install update & restart**, or **Install v<number> & restart** once it knows the version). It needs the double-click launcher. Or paste the install line again: it updates too. Updates never touch the data folder and never wait for a print. Source: `run-and-update.md`.

**How do I stop it?** Settings, Updates, **Stop Deja Vu1** stops it at once. A copy started by the launcher stops on its own 5 minutes after its last page closes, once no page is open on any device (a phone counts), no print is running or paused on a real printer, and nothing is being sliced, installed or copied. A server started by hand does not stop by itself. The print itself does not depend on Deja Vu1: the U1 runs its file by itself. Source: `run-and-update.md`.

**How do I remove it?** Stop it, then delete the folder. Take the printer-screen app off first with **Back to Snapmaker's screen** or **Take Deja Vu1 off the printer** if it was installed. Source: `run-and-update.md`.

**Can it run on a machine with no screen?** Yes. Paste the install line over SSH; the launcher sees there is no screen and prints the address. `DEJAVU_IDLE_MINUTES=0` keeps it from stopping itself. Open `http://<that computer's address>:8000` from another device. Source: `install.md`.

## Printers

**How do I connect my U1?** Printer, All printers, **Find printers**, pick the U1. Or add it by address. It talks to Moonraker on port 7125, which every U1 already runs. Turn on Watch-only mode first if the person wants to look before anything can move. Source: `connect-printer.md`.

**Do I install anything on the printer?** No. Only the optional printer-screen app goes on the printer, and it needs Root Access. Source: `README.md`, `docs/on-printer.md`.

**What is Watch-only mode?** The server refuses every write to a real printer. Reads, the camera and Halt still work. Source: `connect-printer.md`.

**Can it break my printer?** It sends ordinary Klipper commands and checks them first: heater limits, the printer's size, no moves before homing, controls held while a print runs. The person should still watch the first prints, as with any new tool. Source: `safety-and-limits.md`, `docs/terms.md`.

**How many printers?** Up to 12 in one fleet. Source: `overview.md`.

**Does it work with printers other than the U1?** Any Klipper printer with Moonraker adds the same way. The plate, the twin and the checks are made for the U1. A second Klipper printer is tested with a stand-in. Source: `connect-printer.md`.

**Is it tested on a real U1?** Yes, on 22 November 2026, on stock firmware 2.1.2, driven from a Windows 11 computer: live readings, the twin, a two-colour print that finished 80 of 80 layers, pause, resume, skip an object, cancel, Halt in 0.13 s, Restart firmware, Watch-only, the camera and time-lapses, and the AI assistant. Source: `status-and-evidence.md`.

**Does the printer-screen app work?** Yes. It runs on a real U1. Testing it there found faults that are now fixed. It needs Root Access on the printer. Source: `docs/on-printer.md`.

**Does the colour checker exist?** Yes. It runs on a real U1 in a printed holder, and on 22 December 2026 it measured 22 real spools: with four loaded it names the right one 97.1% of the time (15 solid spools with a published colour, 1,365 possible loads). It advises and does not block a print. Source: `docs/colour-checker-benchmark.md`.

## Printing and slicing

**What does Confirm Print do, and can it stop me?** It reads the file and the printer together before a print: moves outside the 270 mm build volume, the colour and material loaded against what the file uses, spool weight, overdue care, whether the bed is clear. It lists reasons with line numbers and blocks, warns or clears. It does not lock the person out: **Print anyway** starts a job the person meant. The server runs the check again at Start. Source: `safety-and-limits.md`.

**Can it tell that two spools are swapped?** Yes, two ways. Confirm Print compares the colours the printer reports loaded with the colours the file asks for before the print. The First layer check then looks through the printer's camera after layer one and reports swapped spools, a wrong colour, a head that printed nothing or a missing piece; it can pause the print. The camera check has been run on drawn pictures and a stand-in printer only, not yet through a real U1's camera. Source: `docs/layer-check.md`, `status-and-evidence.md`.

**Which files does the Slicer take?** STL, 3MF, OBJ and STEP. It also opens projects from eight slicers on the same computer (Snapmaker Orca, OrcaSlicer, Bambu Studio, Creality Print, Elegoo Slicer, QIDI Studio, Flashforge Orca and PrusaSlicer) after the person says yes. Source: `README.md`, `slicing.md`.

**How do I slice?** In the Slicer, press **Engine** to install Snapmaker Orca (about 4 minutes on the test computer), place the model on the U1's plate, give each part a head, then **Slice plate**. 3DBenchy sliced in 12.7 s on the real-U1 test computer. Source: `slicing.md`.

**Does it replace Snapmaker Orca?** No. It can slice with Snapmaker Orca's engine. The person can keep slicing in Orca and open the file in Deja Vu1, or use the plugin in `orca-plugin/`. Source: `README.md`.

**The slice failed. What now?** Read the failure text the Slicer shows, then the failure table in `slicing.md`. A failed slice keeps the engine's whole output, so a bug report can include it. Source: `slicing.md`.

## Phone, network, safety

**Can I use it from my phone?** Yes, on the same network. On the computer press **Connect your phone** on the Overview and scan the QR code with the phone's camera. The phone must be on the same home network and use the computer's address, never `localhost`. Who may use it is the person's choice (Settings, Security). Source: `install.md`.

**Can I use it away from home?** Through a private network such as Tailscale (Settings, Phone & away). Never forward port 8000 through the router: the dashboard has no login. Source: `docs/remote-access.md`.

**Is there a password?** No login. Protection is a Host allowlist, an Origin check, anti-framing headers and a Content-Security-Policy, and a choice of who may use it (anyone on the network, this computer and paired devices, or only this computer). Source: `safety-and-limits.md`, `docs/security.md`.

**Where is my data?** Plain JSON and files in `backend/data/` (`DEJAVU_DATA_DIR` changes it). Updates never touch it. **Download full app backup** is in Settings, Printers & connection, Printer firmware & app recovery. Restoring a backup is not verified on a real U1. Source: `configuration.md`, `run-and-update.md`.

**What leaves my computer?** Nothing by default. Connections start with something the person does: checking for updates, installing the slicing engine, opening an error code's guide, playing an error's video, connecting an AI or an alert service. Source: `docs/privacy.md`.

## The AI assistant and other add-ons

**Is an AI part of it?** Optional. Nothing in the app needs one. The person connects a model on their computer, a Claude or ChatGPT plan they already pay for, or a key from any of 29 services. Source: `docs/ai-assistant.md`.

**Can the AI control my printer?** Only through named steps that the server checks with the same code as the buttons. It cannot start a print (it opens Confirm Print and the person's tap starts it), cannot move the head during a print, and is held to 300 °C and 120 °C, the printer's size, and at most 12 steps. The person picks how much it does without asking. Source: `safety-and-limits.md`.

**What are the error codes?** All 413 of Snapmaker's firmware error codes, in plain words, with Snapmaker's own text and video where it has them. Type a code in the Error guide. Source: `docs/error-codes.md`.

**Which languages?** Ten: English, Spanish, German, French, Italian, Brazilian Portuguese, Simplified and Traditional Chinese, Japanese and Korean. The nine translations are machine translated and no native speaker has read them yet. Source: `generated/switches.md`, `docs/translating.md`.

**Can it send alerts or drive lights?** Alerts go to ntfy, Discord or Telegram. It can drive a WLED strip and exposes 28 sensors to Home Assistant. The automated tests use stand-ins. The Home Assistant link has also been used with a real Home Assistant; the WLED one has not run on a real strip. Source: `status-and-evidence.md`.

## Contributing and reporting

**How do I report a bug?** Open an issue (https://github.com/Jbyjre/Deja_VU1/issues) with the bug template. Tester mode (Settings, off until switched on) keeps a private record that can be attached to the report by the person. A security problem goes through the repository's Security tab. Source: `troubleshooting.md`, `SECURITY.md`.

**How do I change the code?** Read `contributing.md`. Fork, branch, run `python3 tools/preflight.py` and the tests, open a pull request. The maintainer merges. Source: `contributing.md`.

**Is there an API?** The app's own web routes are listed in `generated/routes.md`. They are what the pages call. Read the code before relying on one: no promise of a stable interface is recorded. Source: `generated/routes.md`.

**Where is the demo?** The README links an online demo: the app's own screens with three sample printers, a small slicer that runs in the browser and the printer's screen to press. It does not connect to a printer. Source: `README.md`.
