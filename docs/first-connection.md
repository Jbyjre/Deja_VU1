# Try Deja Vu1 on your own U1

I've used Deja Vu1 on one real Snapmaker U1 with stock firmware 2.1.2, which Snapmaker sponsored through its Innovation Fund.
[What was tested](testing.md) lists what I did with it, from adding the printer to a two-colour print that ran to the end.

One printer can't show everything, though. Yours is on another network, with other filament, and it will find things mine didn't. This
page is about trying it safely and telling me what you saw.

## What it involves

It takes about 30 to 45 minutes on your own. You watch a print you're already running, with Deja Vu1 in **watch-only mode**. In that
mode its server refuses every command to the printer, whether that's pause, resume, cancel, temperatures, home, G-code, start or an
upload, so nothing moves or heats even if you press a button. Only Halt, the emergency stop, still works. Step 2 starts it that way.

You don't install anything on the printer. Deja Vu1 runs on a computer on the same network and talks to Moonraker, the web API that's
built into the U1. A fresh copy has no automation rules and an empty print queue, so all it does is ask the printer for information,
like its live state and print history, until someone presses a control.

There's no login, and anyone who can reach port 8000 on that computer can use the controls. Keep it on your home network while you
try it (see [security](../SECURITY.md)).

## Before you start

- You need a computer on the same network as the U1 (Windows, macOS or Linux) with [Deja Vu1 installed](getting-started.md#on-my-computer).
- Find the printer's address. It's the one Fluidd or Mainsail uses, usually `http://<printer-ip>:7125`.
- Check which firmware the U1 runs, stock or the community Extended Firmware, and its version if you can.

## Steps

1. Get the code with `git clone https://github.com/Jbyjre/Deja_VU1.git`, then `cd Deja_VU1`. You can also use GitHub's
   **Code → Download ZIP**, unzip it and open a terminal in that folder (GitHub calls it `Deja_VU1-main`).
2. Start it so that it saves everything it says to the printer in a file:
   - macOS or Linux: `DEJAVU_WATCH_ONLY=1 DEJAVU_MOONRAKER_LOG=1 python3 backend/app.py 2> dejavu-log.txt`
   - Windows PowerShell: `$env:DEJAVU_WATCH_ONLY = "1"; $env:DEJAVU_MOONRAKER_LOG = "1"; python backend\app.py 2> dejavu-log.txt`

   `DEJAVU_WATCH_ONLY=1` keeps watch-only mode on until you start Deja Vu1 without it, whatever the switch in Settings says. A
   **Watch-only** label stays in the corner next to the notification orb.

   The printer reports several times a second during a print, so the log gets long. That's why `2> dejavu-log.txt` puts it in a file
   in that folder. The terminal still shows the address to open, and if the app doesn't start, the reason is in the file.
3. Open **http://localhost:8000** in a browser on that computer. It will say that no printer is connected.
4. Go to **Printer › All printers**, press **Add printer** and paste the address. The IP address alone (`192.168.1.50`) is enough. If you
   copied it from the browser while the printer's web page was open (`http://192.168.1.50/#/`), that works too, because **Test** and
   **Add printer** tidy it up and use port 7125 when nothing on port 80 is Moonraker. Only add an API key if your Moonraker asks for
   one.
5. After a few seconds the row says **Connected**, or tells you why it isn't.
   [real-printer.md](real-printer.md#what-happens-if-something-is-wrong) explains each message.
6. Watch your print for a few minutes. Compare the heads, temperatures, progress and finish time with the printer's own screen.
7. This step is optional, and only for when you're happy for the printer to move. Stop Deja Vu1, start it again without
   `DEJAVU_WATCH_ONLY=1`, and check that Watch-only mode is off under Settings › Printers & connection. While nothing is printing,
   open **Printer › Control**, press **Move**, then **Home all**, and watch the 3D twin. Its head should travel with the printer's at about the same pace, around a third
   of a second behind, and stop where the printer stops.

   Until the printer has homed, the twin says "Not homed" and shows the head where Deja Vu1 last saw it, or "position unknown" if this
   browser has never seen it homed. It won't show a position that Klipper only assumes. The tag on the working head says "printing",
   "paused" or "on carriage".
8. Open **Details** on the printer's row. You'll see whether the link is open, what state Klipper is in, which heads and chamber sensor
   it found, how much print history it read and the newest 14 messages to and from Moonraker.
9. Save the full record once right after connecting, and again at the end. Open **http://localhost:8000/api/fleet/registry** and find
   your printer's `id`, which looks like `printer-1a2b3c`. Then open `http://localhost:8000/api/printers/diagnostics?printer=` followed
   by that id, and save the page (File → Save Page As). It holds the last 300 messages. Live updates fill that up quickly with the
   detailed log on, so the first save matters.

## What to send back

Tell me what looked right and what looked wrong compared with the printer's screen, and send the pages you saved in step 9 along with
`dejavu-log.txt` from step 2.

Please read them before you share them. They contain the printer's address on your network and can contain the names of your print
files. Your API key isn't in there, only whether you've set one. Take out anything you'd rather keep to yourself.

## Sign up

[Open a "First connection" issue](https://github.com/Jbyjre/Deja_VU1/issues/new?title=First+connection%3A+I+have+a+U1&body=%2A%2AFirmware+on+my+U1%3A%2A%2A+stock+%2F+Extended+Firmware+%28version%2C+if+known%3A+%29%0A%2A%2AComputer+that+will+run+Deja+Vu1%3A%2A%2A+macOS+%2F+Linux+%2F+Windows%0A%2A%2AThank+me+by+name+in+the+release+notes%3F%2A%2A+yes%2C+as%3A+%2F+no%0A)
on GitHub. The questions are already filled in, and you need a free GitHub account. Keep personal details out of it.

If something breaks I'll fix it in the open, and [testing.md](testing.md) will say what was tested and on which firmware.
