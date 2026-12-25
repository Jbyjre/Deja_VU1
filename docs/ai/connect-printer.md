# Connect a printer

Read this when: a person wants to add a printer, a connection fails, or you need to explain what Deja Vu1 does on the printer's network.

## How the link works

Deja Vu1 talks to Moonraker, the web API that runs on the printer. On the Snapmaker U1 Moonraker is built in. There is nothing to install on the printer. The link is one WebSocket per printer for live state and HTTP for commands and files, on port 7125 (the port in the U1's shipped Moonraker configuration). Up to 12 printers can be added.

Deja Vu1 recognises a U1 by `print_task_config`, an object that only Snapmaker's Klipper has.

## Before you start

- The printer is on and on the same home network as the computer that runs Deja Vu1. Guest Wi-Fi can keep devices apart. The U1 joins 2.4 GHz Wi-Fi only.
- If the printer's network settings have a LAN or developer access switch, it is on. Some owners report having to switch it on first.
- On a Mac with macOS 15 or newer, somebody pressed **Allow** when macOS asked whether Deja Vu1 may find devices on local networks. The switch is in System Settings > Privacy & Security > Local Network. While it is off, setup says so and has a button that opens it.
- The person has, or can find, the printer's IP address: on the printer's screen or in the router's list of devices. An IP address is four numbers from 0 to 255 separated by dots, for example `192.168.1.50`. A shorter one is refused with a reason.
- Deja Vu1 is running and the dashboard is open (`install.md`).

## Option 1: find it

Printer > All printers > **Find printers on my network**, then **Add** next to each printer you want. In setup, the printer step searches as soon as it opens and **Connect** next to a printer adds it. It works like this (`backend/discovery.py`):

1. It asks the network over multicast DNS. A U1 announces `_snapmaker._tcp.local.` with its IP address and a host name like `U1-<serial>.local.`. Stock Moonraker announces `_moonraker._tcp.local.`.
2. Where a router drops multicast, it tries port 7125 on every address of this computer's own home network: `10.x`, `172.16` to `172.31` or `192.168.x` only, never anything else.
3. Each answer is checked with `GET /server/info` and `GET /printer/objects/list`. Only real Moonrakers are listed. One that needs an API key says so.

Discovery cannot find every printer across different networks. If nothing appears, use Option 2.

## Option 2: type the address

Printer > All printers > **Add printer**: type the address, then press **Test** or **Add printer**. The name is optional; without one the printer's own name is used. All of these work:

- `192.168.1.50` (Deja Vu1 adds `http://` and the port 7125 itself)
- `http://192.168.1.50:7125`
- An address copied from the browser bar while the printer's web page is open, such as `http://192.168.1.50/#/`. **Test** and **Add printer** tidy it, and use port 7125 when nothing on port 80 is Moonraker.
- A printer that puts Moonraker behind its own web page instead of port 7125: type the full address, for example `http://192.168.1.50`, and it is used as typed.

**Continue** in the setup connects an address that was typed but not tested; if that fails it says why, and pressing **Continue** a second time skips the printer so it can be added later under **Printers**. A port outside 1 to 65535 is refused with the reason. Adding a printer does not start a print.

## Sign-in and keys

- Enter the printer's API key only if it requires one. Do not ask the person to paste it into a chat, and do not put it in a screenshot or a bug report.
- If the printer's web page asks for a login (the community Extended Firmware's **Web Authentication** makes an `admin` user with a random password), a sign-in row appears. The person enters that username and password once. The app signs in with `POST /access/login`, reads the API key with `GET /access/api_key`, and keeps only the key.
- Another way to let this computer in is to add it to `[authorization] trusted_clients` in the printer's Moonraker configuration.

## What success looks like

- The printer's row shows **Connected** within a few seconds, and the dashboard opens on that printer with **Demo data** off.
- Temperatures and print status match the printer's own screen.
- A passing connection test does not prove that every function works. Suggest the watch-only checks below.

## Watch-only first

Watch-only mode makes the server refuse every command that could change the printer: pause, resume, cancel, temperatures, home, G-code, start and uploads. The server answers 409 with the reason. Reads, the camera and Halt (the emergency stop) still work. It was checked on the real U1: 11 kinds of command refused, the printer unchanged.

- In the app: **Settings > Printers & connection > Watch-only mode**.
- From the command line, for one start, which the Settings switch cannot turn off:
  - macOS or Linux: `DEJAVU_WATCH_ONLY=1 python3 backend/app.py`
  - Windows PowerShell: `$env:DEJAVU_WATCH_ONLY = "1"; python backend\app.py`
- A **Watch-only** label shows in the corner while it is on.

A new copy has no automation rules and an empty queue, so until someone presses a control it only asks the printer for information (live state, print history and similar).

## The first-connection routine

`docs/first-connection.md` is a 30 to 45 minute routine for a person who wants to test with their own U1:

1. Start in Watch-only with `DEJAVU_MOONRAKER_LOG=1` and save the log: `DEJAVU_WATCH_ONLY=1 DEJAVU_MOONRAKER_LOG=1 python3 backend/app.py 2> dejavu-log.txt`.
2. Add the printer and watch a print for a few minutes. Compare the dock states, temperatures, progress and finish time with the printer's screen.
3. Optionally, with nothing printing and the person happy for the printer to move: start without Watch-only, open Printer > Control > **Move**, press **Home all**, and watch the 3D twin. Its head should travel with the printer's head at about the same pace and stop where the printer stops. Until the printer has homed the twin card says "Not homed".
4. Open **Details** on the printer's row. It shows whether the link is open, Klipper's state, which toolheads and chamber sensor were found, how much print history was read, and the newest 14 exchanges with Moonraker.
5. For a full record, open `http://localhost:8000/api/fleet/registry`, find the printer's `id` (it looks like `printer-1a2b3c`), then open `http://localhost:8000/api/printers/diagnostics?printer=<id>` and save the page. It holds the last 300 exchanges. It names the printer's address on the network and may name print files. It does not hold the API key, only whether one is set. The person reads it before sharing it.

## What the app says when something is wrong

| Situation | What the person sees | What to do |
|---|---|---|
| Wrong address or port | "... is on the network but refused the connection. The printer may still be starting, or its address changed and another device has this one now", or for a typed port "...refused the connection. Is Moonraker running there, and is <port> its port? (Moonraker usually uses 7125)" | Wait a minute if it just started. Then check the IP and the port, and correct them with **Edit**. |
| Printer off or on another network | "No answer from ... within 5 s. Is the printer on, and on the same Wi-Fi as this computer?" | Power, Wi-Fi, same network. |
| A name that does not resolve | "Can't find 'u1.local' on the network. Check the printer's address" | Use the IP address instead. |
| Moonraker wants a sign-in | "The printer answered and asks for a sign-in" while adding, "The printer asks for a sign-in (401 Unauthorized)" later | Press **Edit** on the printer and enter the username and password of its web page, or its API key; or add this computer to `trusted_clients`. |
| Wrong printer password | "The printer didn't accept that username and password. Check them on the printer's own web page and try again" | Re-enter them. |
| A file name with `#`, `*` or `;` | "The U1 can't start a file whose name contains #, * or ;" | Rename the file. Klipper ends a command's arguments at those characters. |
| Moonraker up, Klipper not | "Moonraker is running, but Klipper isn't connected to it" | Deja Vu1 retries every 2 s. If it stays, look at the printer's own screen. |
| Klipper restarting | An error that clears on its own | Wait. |
| Wi-Fi drops | The last reading stays, labelled "No live link to <name> since 14:02", with Pause, Cancel and Home greyed out; a page opened meanwhile shows no figures | It reconnects on its own: after 1 s, 2 s, 4 s, 8 s, then every 10 s. |
| The address is some other web page | "...answered 'HTTP/1.1 200 OK' instead of opening a live connection - is that address Moonraker?" or "... has no /websocket" | Find the right address. |

A printer that is not connected does not show numbers, and demo data does not fill it in. Demo data means the simulation only.

## Several printers, and other Klipper printers

- Up to 12. In setup, **Connect both U1s** or **Connect all** adds every U1 that needs no sign-in. Printer > All printers lists them, with **Edit** (name, address, sign-in), **Details** and **Remove** on each. Edit keeps the history and the queue. A printer already in the list isn't added twice; the serial number tells. Selecting a printer adds `?printer=<id>` to every request the dashboard makes.
- Any printer that runs Klipper with Moonraker connects the same way and its card says **other Klipper printer**. Its build volume, heads and nozzle size come from Klipper's own report. Files are checked against its own volume, and `T1` on a one-head printer is refused. A printer that does not report its size gets a warning that the bounds check is off, never a guessed size. Only a stand-in printer has played this path.

## When the printer reports an error code

A U1 that pauses or stops on its own raises a code such as `0002-0523-0000-0038`. Deja Vu1 reads it from the printer, shows it on the Printer screen and the Overview, names it in the status line, notifies the person and adds a logbook entry. **What does this mean?** opens Snapmaker's words, guide and video. A pause the person presses shows no code. See `docs/error-codes.md`.

## Do not

- Do not say a printer function works because **Connected** shows. Say what was checked.
- Do not suggest disabling the printer's authentication to make a message go away.
- Do not tell the person to forward port 7125 or port 8000 through the router.
- Do not start a print, a move or a heater for the person. They press the buttons.
