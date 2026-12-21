# Glossary

Read this when: a person uses a word you need to be sure of, or you need a one-line definition to give them. Entries are in alphabetical order. A definition says what the word means in Deja Vu1. A file name after it is where to read more.

**Advice only, Ask every time, Balanced, Hands-on, No approvals.** The five settings for how much the AI assistant does without asking (AI screen, or Settings, Connections). Advice only sends the printer nothing. Ask every time waits for Approve on every change. Hands-on is the start setting and asks only before it ends a print early. `docs/ai-assistant.md`.

**Away from home.** A card (Settings, Phone & away) that helps reach the dashboard from outside the home network through Tailscale, a private network. Never port forwarding. `docs/remote-access.md`.

**Bed mesh.** The printer's measured map of the bed's height. Deja Vu1 keeps each mesh with its date (30 per printer), reads it in words (tilt, bowl, dome, saddle, bump) and compares two. Stand-in only.

**Confirm Print.** The check that runs before any print starts. It reads the G-code and the printer together (build volume, heads and temperatures the file uses, the colour and material in each head, spool weight, overdue care, whether the bed is clear) and returns clear, warn or block with each reason and the line it came from. The server runs it again when Start is pressed. `backend/print_gate.py`.

**Demo data.** A switch in the header that shows simulated printers. They never reach a real printer, and every demo hook in the code starts with `_sim()`. Different from the online demo.

**Dock rings.** LED rings planned for the U1's tool dock. The on-screen states exist; the ring driver is Not built. A WLED strip can show the same states.

**Engine.** The separate program that slices. Deja Vu1 uses Snapmaker Orca (the Slicer's **Engine** button installs it) or another build the person chooses. `slicing.md`.

**Environment variable.** A setting given to a program before it starts, such as `PORT=8791`. Deja Vu1's are the `DEJAVU_*` names in `configuration.md`.

**Extended Firmware.** A community-built firmware for the U1, separate from Snapmaker's stock firmware. Deja Vu1 recognises its camera listing and its web sign-in, tested against stand-ins. `docs/real-printer.md`.

**Farm, Sandbox.** The fleet view (up to 12 printers) and a test area with simulated printers and scripted problems. Practice printers are the simulated ones: Settings, **Show Practice printers**.

**G-code.** The list of commands a slicer writes and a printer follows, line by line: heat, move, extrude, change head. Deja Vu1 reads a file's G-code to show time, filament, heads and colours, and to find problems.

**Halt.** Klipper's emergency stop. It always goes through, even in Watch-only mode and during an update. After Halt the printer is in shutdown until **Restart firmware**, which the server refuses unless the printer reports an error.

**Head.** One of the U1's four toolheads, T0 to T3. Each loads one filament. A job gives each object a head, or a colour that maps to one.

**Host allowlist.** The list of names the server answers to (an IP address, `localhost`, a name with no dots, a `.local` name, and anything in `DEJAVU_ALLOWED_HOSTS`). Another name gets HTTP 421. It stops a web page from reaching the dashboard by pointing its own domain at it.

**Klipper.** The firmware software that runs a 3D printer's motion and heaters. The U1 runs it, with Moonraker in front. Its command words (such as `SET_PRINT_EXTRUDER_MAP`) are what Deja Vu1 sends through Moonraker.

**Launcher.** `start.py` and the double-click files `start-windows.bat`, `start-mac.command` and `start-linux.sh`. They start the server and open the window or browser. The in-app **Install update & restart** needs the launcher (`DEJAVU_LAUNCHER=1`).

**Logbook.** The record Deja Vu1 keeps of faults and events. It wrote fault entries by itself on the real U1, including the printer's own pause for a dirty bed and both Halts.

**Look.** A colour and layout theme (Glass, Workbench, Control room, each in light and dark). The printer screen has its own ten looks. A look changes appearance only.

**Module (switch).** A feature that can be switched on or off in Settings. A switched-off module's routes answer 403 and its background work stops. `generated/switches.md`.

**Moonraker.** The web API that every U1 already runs in front of Klipper, on port 7125 (HTTP and WebSocket). Deja Vu1 talks to the printer only through it.

**Online demo.** A public web page that plays a recording of three sample printers. It never connects to a printer. The README's "Try it first" links it.

**Origin check.** A check on every POST and on the live link: a request from another site (`Sec-Fetch-Site: cross-site`, or an Origin that differs from the Host) gets HTTP 403. A request with no Origin header is allowed.

**Pairing.** A device types a six-digit code shown on a device that is already paired. Only a hash of its key is stored. Unpairing withdraws it at once. Settings, Security chooses who may use Deja Vu1: any device on the network, this computer and paired devices, or only this computer. `docs/security.md`.

**Plate.** The U1's print bed as the Slicer shows it. Objects are placed, turned, cut and given heads on it. A project can hold several plates.

**Plugin.** An add-on that adds a pane, checks before a print or actions for automations. Each says what it may do and the person ticks each permission. Its pane runs in a sandbox that cannot read the page around it. `docs/plugins.md`.

**Practice printers.** See Farm, Sandbox.

**Print anyway.** The button that starts a print past Confirm Print's reasons, including a block. It exists because the printer's firmware decides what is impossible. The person presses it after reading the reasons. The print queue's automatic starts never use it.

**Print watch.** An optional AI check that looks at the camera during a print and follows a rule the person sets. It can pause a print and never cancels or starts one.

**Printer screen (on-printer).** Deja Vu1 as a screen app for the U1's 480 x 320 touchscreen, plus a phone page the printer serves. It needs Root Access and about 20 MB under `/userdata/dejavu1`. Earlier versions ran on a real U1 and showed faults that this release fixes, and the fixes are tested against stand-ins only. **Back to Snapmaker's screen** undoes it. `docs/on-printer.md`.

**Rate limit.** A cap on requests per second (HTTP 429). It never holds back Halt, Pause or Cancel. `DEJAVU_RATE_LIMIT` in `configuration.md`.

**Restart firmware.** Brings the printer back from shutdown after Halt. It took 8 to 10 seconds on the real U1, twice.

**Root Access.** A setting on the U1's own screen (Settings, Maintenance) that Snapmaker added in firmware 1.2.0. The printer-screen install needs it. The terms shown on that screen are Snapmaker's, and the person accepts them.

**SHA-256 pin.** A checksum written in the code for each known engine download (the v2.4.1 files, hashed on 21 November 2026). A newer release is checked against the digest GitHub lists. A file with neither is refused unless the person presses **Install anyway**, and it is recorded as unverified.

**Snapmaker Orca.** Snapmaker's slicer, a fork of OrcaSlicer. Deja Vu1 runs its engine as a separate program. Release 2.4.1 is the one the Slicer installs.

**Spoolman.** A separate self-hosted filament inventory. Deja Vu1 can import its spools (tested against a stand-in built from its API source).

**Stand-in.** A program or a set of tests that behaves like an outside thing so Deja Vu1 can be tested without it: `tests/fake_moonraker.py` for Moonraker, `tools/stand-in-printer.py`, `tools/stand-in-engine.py`. A stand-in shows that Deja Vu1 follows the thing's published rules. It does not show that the real thing behaves the same way.

**T0 to T3.** The four heads, numbered from zero.

**Tailscale.** A private network app. The Away from home card uses it. A stand-in `tailscale` program answered in Tailscale's own format in tests; it has not been installed on the real-U1 test computer.

**Tester mode.** An opt-in private record of what went wrong while using the app (off until switched on in Settings). It stays on the computer and is sent nowhere. A report reaches anyone only if the person attaches it to a GitHub bug report. `docs/beta-testing.md`.

**Time-lapse.** A video built from camera frames during a print. A 12-frame one played in the browser on the real U1.

**Twin (3D twin).** A 3D model of the printer that follows its real state and draws the print layer by layer from the G-code. Pressing a head, a spool or the bed controls it. Its quiet line says how old its reading is. `.claude/rules/twin.md`.

**Watch-only mode.** The server refuses every write to a real printer (HTTP 409 with a reason). Reads, the camera and Halt still work. Settings, Printers & connection, or `DEJAVU_WATCH_ONLY=1`. The real U1 refused 11 kinds of command in it.

**WebSocket.** A connection that stays open so a server can push updates. The browser opens one to `/api/live`, and Deja Vu1 opens one to each printer's Moonraker.

**WLED.** Open-source firmware for LED strips. Deja Vu1 can drive a strip to show printer states (tested against a stand-in).

**Your changes.** A folder for restyling Deja Vu1 that updates leave alone. `docs/your-changes.md`.
