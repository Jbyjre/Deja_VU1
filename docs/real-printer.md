# Connecting a real printer

Deja Vu1 talks to a printer through **Moonraker**, a web API that runs on the printer. The U1 has it built in, so there's nothing to
install.

## Adding it

1. Find the printer's address on your network. It's the one Fluidd or Mainsail uses, usually `http://<printer-ip>:7125`.
2. In the app, go to **Printer › All printers**, press **Add printer** and type the address. `192.168.1.50` is enough, since the
   app adds `http://` and port 7125. **Test** tries the address without saving it, and **Add printer** adds it. The name is optional:
   left empty, it is the name the printer itself has.

   If the printer's web page has a login, a sign-in row comes up, and you enter that username and password once. (The Extended
   Firmware's **Web Authentication** makes an `admin` user with a random password.) The app signs in with `POST /access/login`, reads
   the printer's API key with `GET /access/api_key` and keeps only the key. You can also paste an API key yourself.
3. It connects straight away. After a few seconds the row says **Connected**, or tells you why it isn't. The app then opens on that
   printer with demo data off.

**Details** on the printer's row shows what you'd need to sort out a first connection: whether the link is open, Klipper's state, which
heads and chamber sensor were found, how much print history was read and the newest 14 messages in both directions. The full record
holds the last 300 and is at `GET /api/printers/diagnostics?printer=<id>`, with the id from `GET /api/fleet/registry`. The server's
terminal prints every command it sends and every failure. If you start it with `DEJAVU_MOONRAKER_LOG=1` it prints everything, WebSocket
messages too.

## More than one printer

Up to 12 printers fit in one Deja Vu1. **Find printers on my network** lists every printer it finds, and each one has its own **Add**
button. In the first setup, **Connect both U1s** (or **Connect all**) adds every U1 that needs no sign-in at once. A printer that is
already in the list isn't added twice: Deja Vu1 knows it by its serial number, even when its address has changed.

The same list, under **Printer › All printers** and **Settings › Printers & connection**, is where you change one later:

- **Edit** changes its name, its address, or the sign-in it uses. The print history, the queue and the upkeep stay with it.
- **Details** shows what the connection is doing.
- **Remove** takes it off the list after a second press. Nothing changes on the printer.

A printer that your router gave another address is found again by its serial number, so there is usually nothing to do. If you rename a
U1 on its own screen, the new name shows here too, unless you typed a name of your own.

## Finding it without typing an address

**Find printers on my network** (`backend/discovery.py`) tries this in order:

1. It asks the network over multicast DNS (mDNS), which is how devices at home announce themselves. Snapmaker's U1 build of Moonraker
   announces `_snapmaker._tcp.local.`, with its IP address in the record and a host name like `U1-<serial>.local.`
   ([Snapmaker/u1-moonraker](https://github.com/Snapmaker/u1-moonraker) `a308cfa`, `moonraker/components/zeroconf.py`, which
   `lava/moonraker.conf` turns on with `[zeroconf]`). Stock Moonraker announces `_moonraker._tcp.local.`.
2. Some routers block those announcements. So it also tries port 7125, the one in the U1's own `lava/moonraker.conf`, on every address
   of this computer's home network. That's always 10.x, 172.16-31.x or 192.168.x.
3. It checks each answer with `GET /server/info` and `GET /printer/objects/list`, so only real Moonrakers end up in the list. A U1 is
   recognised by Snapmaker's `print_task_config` object, and one that needs an API key says so.

Test (`POST /api/printers/test`) does step 3 for an address you typed, before it's added. A port outside 1-65535 is refused and
you're told why.

## What happens if something is wrong

| What's wrong | What you see |
|---|---|
| Wrong address or port | "… is on the network but refused the connection. The printer may still be starting, or its address changed and another device has this one now". With a port you typed: "…refused the connection. Is Moonraker running there, and is <port> its port? (Moonraker usually uses 7125)" |
| The printer is off, or not on this network | "No answer from … within 5 s. Is the printer on, and on the same Wi-Fi as this computer?" |
| The name can't be found | "Can't find 'u1.local' on the network. Check the printer's address" |
| Moonraker wants a sign-in | "The printer answered and asks for a sign-in" while you add it, and "The printer asks for a sign-in (401 Unauthorized)" on one you already have. Press **Edit** on it and enter the username and password of its web page, or its API key. Adding this computer to `[authorization] trusted_clients` works too |
| Wrong printer password | "The printer didn't accept that username and password. Check them on the printer's own web page and try again" |
| A file name with `#`, `*` or `;` in it | "The U1 can't start a file whose name contains #, * or ;". Klipper stops reading a command at those characters (`klippy/gcode.py`), and firmware 2.0.0 refuses the empty name that's left. Rename the file |
| Moonraker is up but Klipper isn't | "Moonraker is running, but Klipper isn't connected to it". It tries again every 2 s, as Moonraker's docs say to |
| Klipper is restarting | The printer shows an error ("Moonraker is running, but Klipper isn't connected to it", or "Klipper is starting up") and then recovers by itself |
| The Wi-Fi drops | A page that's already open keeps its last reading, labelled "No live link to <name> since 14:02", with Pause, Cancel and Home greyed out until the printer answers. A page you open in the meantime shows no numbers and says "<name> isn't answering" with the reason. It reconnects on its own after 1 s, 2 s, 4 s and 8 s, then every 10 s |
| The address is some other web page | "…answered "HTTP/1.1 200 OK" instead of opening a live connection - is that address Moonraker?", or "… has no /websocket" when it answers 404 |

A printer that isn't connected shows no numbers, and the app doesn't fill the gap with demo data.

## When the printer reports an error code

When a U1 pauses or stops a print on its own, it gives a code such as `0002-0523-0000-0038`. Deja Vu1 reads it from the printer, shows it
on the Printer screen and the Overview, names it in the status line ("Paused: Printing Anomaly (0002-0523-0000-0038)"), sends you a
notification and writes it in the logbook. **What does this mean?** opens Snapmaker's own words, guide and videos for that code. If you
press pause yourself, there's no code. [Error codes](error-codes.md) has the rest.

## Other Klipper printers

Deja Vu1 is made for the Snapmaker U1, but you can add any printer that runs Klipper with Moonraker the same way. Its card says
**other Klipper printer**. This has only been tested with a stand-in, a one-head 235 × 235 × 250 mm cartesian printer, and not with a
physical printer yet. Here's what's different:

- The printer describes itself. The build volume comes from Klipper's axis limits (`axis_minimum` and `axis_maximum` in the `toolhead`
  status), the heads from the extruders it lists, and the kinematics and nozzle size from its config file (`configfile` → `settings`,
  read once per connection). I checked that against Klipper's source at `ee2c6fb`. Only Snapmaker's Klipper has `print_task_config`,
  which is how a U1 is recognised.
- Files are checked against that printer's own size and number of heads. A file that fits a U1 but not a 235 mm bed is refused, and so
  is `T1` on a printer with one head. If a printer doesn't report its size, you get a warning that this check is off, because a guessed
  size would be worse. The `PRINT_START` warning is only for the U1, since other printers name that macro their own way.
- The parts that belong to the U1 stay empty: dock sensors, the colours of loaded filament and the 3D twin. The twin's card shows the
  size, heads, nozzle and position the printer reports instead.
- Some printers have Moonraker behind their own web page and not on port 7125. Type the full address (`http://192.168.1.50`) and
  Deja Vu1 uses it exactly like that.

The Slicer, mixed layer heights and the converter are still made around the U1's presets.

## What was checked, and against what

I wrote the connection (`backend/moonraker_client.py`) from the source code and documentation of Moonraker, Klipper and Snapmaker's U1
firmware, and it runs on a real U1 with stock firmware 2.1.2 ([what was tested](testing.md)). Every release is also tested against a
stand-in server built from the same source (`tests/fake_moonraker.py`), over real sockets with real HTTP, a real WebSocket handshake,
masked frames and JSON-RPC.

These are the versions I read:

- Moonraker: [Arksine/moonraker](https://github.com/Arksine/moonraker) `1cfb0c4`
- Snapmaker's U1 Moonraker: [Snapmaker/u1-moonraker](https://github.com/Snapmaker/u1-moonraker) `a308cfa`
- Klipper: [Klipper3d/klipper](https://github.com/Klipper3d/klipper) `ce7002b`
- Snapmaker's U1 Klipper: [Snapmaker/u1-klipper](https://github.com/Snapmaker/u1-klipper) `10f2f69`, read again at `93cb12f` (firmware
  2.0.0, October 2026)
- The community Extended Firmware:
  [paxx12-snapmaker-u1/SnapmakerU1-Extended-Firmware](https://github.com/paxx12-snapmaker-u1/SnapmakerU1-Extended-Firmware) `417e639`,
  and its camera service [paxx12/v4l2-mpp](https://github.com/paxx12/v4l2-mpp) `9279584` (camera addresses and the Web Authentication
  login)

Reading them was worth it. Each of these would have been a bug the first time it met a real printer, and none of them showed up with
the simulated one:

- States: Klipper calls idle `standby`, and a cancelled print stays `cancelled`, while the simulation used `ready` for both. If
  Klipper ever adds a state, it's reported as an error and not guessed at.
- Partial updates: `notify_status_update` only carries the fields that changed (Klipper's `webhooks.py`), so each one is merged into
  the last full copy. Replacing the copy would have lost every temperature that hadn't changed.
- Commands return "ok" and not a state. `PAUSE` and `CANCEL` change the state before they reply, but `RESUME` and
  `SDCARD_PRINT_FILE` only schedule it (`virtual_sdcard.py`). So the app reads the printer until it moves, and says so if it doesn't.
  `PAUSE` on an idle printer answers "ok" and does nothing useful, which is why the app's own checks come first.
- The U1's refusal looks like success. When it's busy, its Moonraker refuses a start with a *200* whose result is
  `{"state": "error", ...}` (`klippy_apis.py`). The app treats that as a failure.
- Temperatures name the physical heater. On the U1, `M104 T1` goes through the print's filament mapping (`extruder_map_table`), so
  "heat T1" could heat a different head. The app sends `SET_HEATER_TEMPERATURE HEATER=extruder1`.
- The U1's own objects: its heads are `extruder` … `extruder3`, and each head's dock sensor reports `PARKED` or `ACTIVATE`.
  `print_task_config` says what each head has loaded (`filament_exist`, `filament_type`, `filament_color_rgba`) and how the file's T0–T3
  map to heads. "NONE" there means unknown, so it's shown as unknown and not as white. Confirm Print follows the mapping to the head
  that will really print.
- History: you get 50 jobs a page unless you ask for more, which would have undercounted print hours for maintenance. The newest
  come first, the running job is listed as `in_progress` (it was being counted as a failure), times are in Unix seconds and filament is
  in millimetres. Where the file has the slicer's own weight, that's used.
- File metadata: the U1's Moonraker names some fields differently from upstream (`filament_colour` as one `#RRGGBB;#RRGGBB` string,
  `filament_weight` per filament, no `referenced_tools`), and the app reads both.
- Uploads: each upload has a SHA-256 checksum that Moonraker checks (it answers 422 if the file arrived damaged), so a cut-off
  upload doesn't get printed. Its reply is the only one that isn't wrapped in `{"result": ...}`.
- Errors: they come as `{"error": {"code", "message"}}`, and Klipper's refusals are 400 with its own words. The U1 sometimes sends a
  JSON-coded message, which the app unpacks into words.
- **M112** typed in the console uses Moonraker's emergency stop (on the U1 only over the WebSocket), because `M112` through the G-code
  endpoint waits behind every queued move.
- Homing during a print is refused, because Klipper would run `G28` between the print's own moves.
- Layers: Klipper only knows the layer if the slicer sends `SET_PRINT_STATS_INFO`. Otherwise it's worked out from the nozzle height
  and the file's layer height, the way Mainsail and Fluidd do it, and marked as an estimate.

### Spool tags and plates (14 December 2026)

When the printer lists `filament_detect`, Deja Vu1 reads each head's spool tag (maker, material, colour, temperatures, diameter, weight
and whether it's Snapmaker's tag), and the Filament card offers to add it to your spools. If the printer reports nothing for a head, the
card says so. I built this from Snapmaker's published firmware source and a stand-in printer. It hasn't read a real RFID spool yet.

You set the plate per printer, under Temperatures, bed. The suggestion and Confirm Print quote Snapmaker's tables for the textured and
smooth PEI plates and the wiki's build plate guide (glue, and the highest bed temperature). Confirm Print warns you when a file was
sliced for a different plate, because the printer takes its nozzle height from the plate in the file.

## Where printers can differ

Another firmware version, the community Extended Firmware or another Klipper printer can still differ from the published source. These
are the places where you'd notice, and what the app does about each one. The Details panel and the terminal log
(`DEJAVU_MOONRAKER_LOG=1`) show every message.

- The size files are checked against: Snapmaker gives a 270 × 270 × 270 mm build volume for the U1, and Confirm Print and the Slicer
  use that. The firmware reports wider limits for the print head (271 × 335 × 275 mm on firmware 2.1.2, read on 22 November 2026),
  because the head also travels to its docks and parking places. That isn't extra printing space, so a file that prints outside
  270 × 270 × 270 mm is refused even if the head could get there.
- The U1's filament and dock objects (`print_task_config` and the park sensors) follow Snapmaker's source. How a spool you loaded by
  hand appears there is worked out from the defaults in `print_task_config.py`.
- Layer numbers: the published profiles don't say whether Snapmaker's U1 profile sends them to Klipper. If it doesn't, layers are
  estimated.
- **The chamber sensor's name** isn't in the published source. Any `temperature_sensor`, `temperature_fan` or `heater_generic` with
  "chamber", "cavity" or "enclosure" in its name is used, and if there's none, the chamber panel says it isn't reported.
- Dock errors: when filament runs out on the U1, the print pauses with the printer's own message. A separate error light per dock
  isn't mapped yet.
- **Moonraker's update manager** may not be turned on in the U1. If it isn't, the Updates panel says so and doesn't claim you're up to
  date.
- Timing: commands get up to 90 s (macros), homing gets 180 s, and a start is read back for 12 s. Those are generous guesses and I
  haven't measured them.
- Authorization: API keys and trusted clients follow Moonraker's docs.
- Skipping one object: the `exclude_object` status and command follow Snapmaker's u1-klipper source, and Snapmaker's U1 process
  profile turns object labels on. If the printer doesn't list it, the Control tab says the print's objects aren't labelled.
- **Filament after a change on the touchscreen** is asked for every 30 s and also pushed by the printer. I chose the 30 s; it isn't a
  measured delay.
- The U1's own chamber camera: Camera → Show built-in camera first asks Moonraker which cameras it knows (`/server/webcams/list`,
  Moonraker's `webcam.py`). The Extended Firmware lists its camera there with `snapshot_url: /webcam/snapshot.jpg` on port 80, and a
  partial address like that is on the printer itself, the way Moonraker reads it. If no listed camera answers, the app opens a separate
  monitor connection with Snapmaker's `camera.start_monitor` (WebSocket only, with the integer `req_id` that `repeater.py` expects, and a
  `{"state": "failed"}` reply counts as a failure), reads `/server/files/camera/monitor.jpg` and closes it when it's idle. It ignores a
  listed address on any other machine. The camera and time-lapses have run on a real U1 with stock firmware. The Extended Firmware's
  camera path has only been checked against its source and a stand-in.
- Find my printer's camera (Printer › Camera & time-lapses) tries the listed camera's MJPEG feed next to its player
  (`/webcam/stream.mjpg` from the Extended Firmware's `stream-http.py`), then `/webcam/?action=stream`. It keeps the first one that
  answers with a picture and saves it as the live feed address. The manual stream and the time-lapse settings are separate, and apply to
  all printers.
