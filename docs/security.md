# Security

This page is about who can reach Deja Vu1, what protects it and what doesn't, with a way to check each claim. If you found a problem, [SECURITY.md](../SECURITY.md) says how to report it. Settings, Security shows the same facts
for your own copy while it runs.

If you only read one thing: Deja Vu1 has no password, so by default anyone on your home network who opens its address can use it. That's fine on a network you trust. If you share yours, open Settings, Security and choose **This computer and paired devices**.

## What you are protecting

Deja Vu1 runs on your computer and talks to your printers. Anyone it lets in can see the cameras, read your files and projects, and send commands such as pause, cancel, heat and move. Its address on your network is plain `http`, so what goes over the network isn't encrypted.

Three things can reach it:

1. **Other devices on your network**, like a phone, a guest's laptop or a smart TV.
2. **A web page you open.** Your browser runs that page's code on your computer, and it can try to send requests to `localhost` or to your network address.
3. **A file you open**, such as a model, a project or a G-code file from someone else.

## Who can use it: three choices

You choose this in Settings, Security, "Who can use Deja Vu1". The server checks it on every request, including the live connection. A change counts right away, and it never locks out the computer Deja Vu1 runs on.

| Choice | Who gets in | What changes |
|---|---|---|
| **Any device on my network** (the default) | Every device that can open the address | Nothing is held back. Fine at home on a network you trust. |
| **This computer and paired devices** | This computer, and devices that typed a pairing code once | Any other device is asked for a code. If you unpair a device, its key stops working at once. |
| **Only this computer** | This computer only, reached as `localhost` | Paired devices are turned away too, other devices don't get the page, and the network port closes at the next start. A phone, the Wi-Fi colour checker and Away from home stop working. |

"This computer" means a request from the computer itself that names `localhost`, `127.0.0.1` or `::1`. If a request comes in through a tunnel's name or the computer's own network address, it counts as another device, even from the same machine. No header changes that, because a web page can set any header it likes.

Your computer can switch to any of the three. A paired device can only tighten it to "paired devices", so a lost phone can't undo the lock and a device can't shut itself out. Unpairing everything at once and clearing the activity list can also only be done on the computer.

How pairing works (`backend/pairing.py`): a device types a six-digit code shown on a device that already has
access. A code lasts 10 minutes, pairs one device, and stops working after 5 wrong tries. The device then holds a
random 256-bit key in an `HttpOnly`, `SameSite=Strict` cookie for a year. Only a hash of the key is stored. At most
50 devices can be paired. Each paired device is listed with its browser, its address when it paired and when it was
last seen.

While the choice is "any device", a stranger on your network could also pair their own device, because the code is shown to
whoever asks. Pairing adds nothing until you choose "paired devices". So if you think a device you don't know has
paired, press **Unpair all** in Settings, Security first, and then tighten the choice.

## What protects it

This is the exact list, for anyone who wants to check it. Most of it is tested by `python3 -m unittest tests.test_security`, and
the other tests are named where they apply.

- **Names that only your own network could have given** (`host_is_local`). A request that names a public web
  address is refused with `421`. This stops DNS rebinding: a page that points its own domain at your computer to
  get around the browser's rules. A tunnel's domain goes in `DEJAVU_ALLOWED_HOSTS`.
- **Another website cannot send a command.** Every `POST` and the live connection must come from the dashboard's
  own address. The server checks the `Origin` header and the browser's own `Sec-Fetch-Site` label, which a page
  cannot change. No answer carries a cross-origin permission header, and `OPTIONS` is refused, so another site
  cannot read an answer either.
- **Pages run scripts only from Deja Vu1's own files** (Content-Security-Policy). The page has no inline handler
  and no inline script, so markup that slips past an escape cannot run. The two small inline scripts of
  `offline.html` and `welcome.html` are allowed by their exact hash. `node tools/csp-check.js` opens every
  screen in Chromium with the policy enforced and fails on any blocked script.
- **Only this computer picks the program that slices.** A different path for the slicer program is refused from any
  other device, because Deja Vu1 will run that program (`test_an_unpaired_device_cannot_change_the_choice_or_the_program_that_slices`).
  Even from this computer, the program's file name must contain "orca". Sending the path that is already set changes
  nothing, so a form saved from a phone still works.
- **Browser powers the app never asks for are off.** Geolocation, microphone, payment, USB, HID and MIDI are
  switched off for the page and for anything inside it. The camera, Web Serial (the colour checker over USB),
  fullscreen, the clipboard and WebXR (the AR preview) work for the page's own address only.
- **Plugin panes run in a sealed frame.** A pane is its own page with its own policy, in a frame with no origin
  of its own, so it cannot read Deja Vu1, its storage or its cookies. It gets a network connection only when you
  granted the plugin "network".
- **Limits.** At most 256 requests are answered at once, and a 257th connection is closed. A file upload over
  64 MB, and any other request body over 1 MB, is refused before it is read. A connection that sends nothing
  for 60 seconds is closed.
- **A limit on how often commands arrive.** One address can send at most 60 printer commands (the control, queue,
  fleet and print routes) and 300 other commands every 10 seconds. Over the limit, the server answers `429` with the
  seconds to wait, and nothing reaches the printer. The emergency stop, Pause and Cancel are never held back, and
  neither are the routine posts a page or a sensor sends. The count uses the address the connection came from, never
  a header the sender can set. Settings, Security shows the numbers and how many commands were held.
- **A print file that rewrites the printer's own settings is listed before it prints.** Confirm Print reads each
  line the way Klipper does and warns about commands that change what the printer keeps or how its motors and heaters
  are driven: `SET_TMC_CURRENT`, `SET_TMC_FIELD`, `SET_EXTRUDER_ROTATION_DISTANCE`, `FORCE_MOVE`,
  `SET_KINEMATIC_POSITION`, `STEPPER_BUZZ`, `MANUAL_STEPPER`, `PID_CALIBRATE`, `Z_OFFSET_APPLY_ENDSTOP` and
  `Z_OFFSET_APPLY_PROBE`. `SAVE_CONFIG` blocks the file, because it rewrites the configuration and restarts the
  printer's software. A tuning test that heats past the limit is an error. The list comes from Klipper's own G-code
  reference. `SET_GCODE_VARIABLE` is not on it, because printer profiles use it to pass settings to their own macros.
- **The Console will not drive the head through a print.** While a print is running or paused it refuses a command that moves the head, homes or probes it, or changes how the print's moves are read (`G28`, `G1`, `G90`,
  `BED_MESH_CALIBRATE`, a tool change and the like), with the reason in words, as the buttons already did. Heating, fans, speed, flow and the emergency stop stay open.
- **The Printer screen's own buttons keep to the same rule, and a few more.** While a print runs or is paused, homing, moving the head, extruding (while it runs), head changes, feeding, turning the motors off, probing the bed and the printer's own macros are refused in words; heating, fans, speed, flow, pressure advance and the nozzle height nudge stay open. A hand move cannot put the nozzle below the printer's lowest Z plus 0.1 mm (raised by its Z offset), a move down is refused when the printer has not said where the nozzle is, and a heater target above the limit the printer's own configuration gives is refused. A second move, home, extrusion, head change, feed or macro waits (409) while one is still running on that printer. `tests/test_control_safety.py` checks each of these against the real server and a stand-in printer.
- **Settings commands come from this computer only.** The Console sends any line typed on the computer Deja Vu1
  runs on. Another device, paired or not, can send what the buttons can send (heat, move, macros) and is refused the
  commands above, with the reason in words. The file editor never inserts one, and the assistant sends only
  read-only G-code.
- **Forget all keys** (Settings, Security, this computer only, with a confirmation) removes every saved AI key,
  every paired device, every key, token, password and webhook address in the app's settings files, and the user name
  and password inside a saved address. It also removes the earlier copy the app keeps beside each settings file,
  which would still hold what was just removed. Printers stay in the list and ask for their key again. Nothing is
  sent anywhere. Tested by planting a key of each kind and searching every file in the data folder, hidden copies
  included.
- **File names.** A name is cut down to plain letters, digits and a few signs. Folders, hidden names, markup and
  the Windows device names (`CON`, `NUL`, `COM1` and the like) cannot survive, and only `.gcode`, `.3mf`, `.stl` and
  `.obj` are kept.
- **Archives.** A 3MF or a backup is a zip. Every part's size is checked before it is unpacked, a part over
  512 MB or a total over 1 GB is refused, and a name that points outside the folder is refused. A 3MF's XML
  with a document type declaration or an entity is refused in every encoding, because those can make a small file
  unpack into gigabytes.
- **Model links.** Only `https`, no user name or password in the address, at most five redirects, and only public
  sites: an address on this computer or your own network is refused. The address that was checked is the address
  that is used.
- **Secrets.** A saved token is masked when the page asks for settings, the masked text never overwrites the real
  token, and tokens are left out of backups. Tested with a Home Assistant token, a Telegram bot token and a
  Discord webhook. The AI keys go to the system's own key store where there is one (`backend/ai_vault.py`).
- **Backups leave out who may use Deja Vu1.** Paired-device keys, the choice and the activity list never travel in
  a backup, and a backup made by an older version that holds them has them dropped when it is restored. Without
  that, restoring an old backup would bring back a device you had unpaired.
- **Updates.** Downloads come from GitHub's own hosts only. A stable release is installed only when GitHub lists
  a SHA-256 digest for it and the file matches that digest. An older release is refused: the installer takes a
  newer version, or the same version to repair this copy. Settings, Updates says where this copy came from and what
  it was checked against: for a release, the digest GitHub published; for a newest build, GitHub's own record of
  each file. A copy that was not installed by the updater says so. None of it is signed.
  Before any file is written, every name in a release package is checked. A name that could land outside the app
  folder (`..`, a drive letter, a full path, a backslash) stops the whole update and changes nothing. A link, a name
  Windows can't use, a file inside the data folder, a git or cache file, or a second name that differs only in
  capitals is left out on its own, and the note after the restart names each one; the rest installs
  (`tests/test_release_left_out.py`).
- **Reading changes nothing.** A web page can make your browser ask for an address, and the Origin check covers
  only `POST`. So no `GET` route changes what you set. `python3 tools/security-audit.py` asks all 128 of them twice
  in an empty data folder and fails if the second round changes a file. The first round only creates files with
  their defaults.
- **Every command passes the same checks**, whichever device sent it: watch-only mode, Confirm Print, the
  printer's own refusals and the assistant's limits.
- **Files on the printer are handled by name only.** Files, On the printer renames, deletes, downloads and copies the printer's G-code files.
  A path from the browser is checked before it reaches the printer: no leading slash, no `..`, no control characters, G-code files only,
  and a picture only from inside the file's own folder. The file the printer is running is never renamed or deleted, a rename never
  replaces a file the printer already holds, and a copy into your Files never replaces a file you added yourself.
- **Send to phone is one file, for ten minutes, from this computer only.** On a library file or a kept time-lapse, Send to phone makes a link
  (`/s/` and a random 192-bit key) and shows it as a QR code. Only a browser on the computer running Deja Vu1 can make, list or stop a link, never a
  paired phone or another device. The link opens that one file as a download for any device on your network that has it, paired or not, even
  when "paired devices only" is on, because the key is the permission and you made the link on purpose. It ends after ten minutes or when you press
  Stop sharing, at most twelve links are open at once, and a restart of Deja Vu1 ends them all (they live in memory only). The phone never names
  a file: the link holds the name you pressed and the file is found again by the same name check as everywhere else. An unknown, ended or stopped
  key gets the same answer. The key is not written to disk, to the console or to a log, and the list the page reads holds no key. With "only this
  computer" on, no link is made and an old one is refused. `backend/share_links.py`; `tests/test_share_links.py` (30 tests) and
  `node tools/share-check.js` check it. Anyone on your network who has the link can save that one file until it ends: do not post a QR code in a
  place others can see it.
- **Your changes are written at this computer only.** Settings, Your changes loads a stylesheet and a script from a
  folder in the data folder into every page, so they can change anything the page can. No route writes those files:
  you or an AI you start on this computer does. Setting up the folder, opening it and switching the changes on or off
  answer `403` from any other device, which also never sees the folder's path. Only `style.css`, `script.js` and
  pictures and fonts in `files/` are served, by name, never through a link or a path, 2 MB each at most. A restored
  backup holds them off until they are switched on again here, and `?mine=0` opens one visit without them. The page
  policy still applies, so the script cannot load code from another site. `backend/your_changes.py`;
  `tests/test_your_changes.py` checks it ([Your changes](your-changes.md)).
- **Your own AI app has three steps: off, look, help.** The connection (MCP, a common way for AI apps to use other programs) is off until
  you switch it on, and only at the computer running Deja Vu1; another device gets `403`. Look reads and changes nothing. Help adds a light,
  a fan, a pause, a file in the queue and a new file with the rest of a stopped print. Heating, cancelling, starting a print, and writing rules that act later are refused at every step,
  in the server, whatever the app asks. Module switches and watch-only apply as everywhere else, and the card in Settings lists the last
  calls. A file name or a note can hold words meant to steer an AI, so leave it on look unless you need more.
  `backend/ai_bridge.py`; `tests/test_ai_bridge.py` checks it ([Your own AI app](ai-apps.md)).
- **The radio plays in your browser.** The page policy lets sound come from other sites, never scripts, styles or frames. A station sees the
  address of the device that plays it. Station names and addresses from the directory are checked and escaped before they are shown.

## What it does not protect against

- **A device you let in.** With "any device on my network", anyone on the network can do what you can, including cancelling a print. Choose "paired devices" if you share the network.
- **Anyone who can read your computer's files.** Settings, notification tokens and the library are plain files in the data folder.
- **Anyone who can write your computer's files.** A script in the Your changes folder runs in every page that opens Deja Vu1 while the changes are on. That goes for code your AI writes there too, so read it before you rely on it.
- **Traffic on your network.** It's plain `http`. When you're away, use Away from home (Tailscale) and never open a port on your router.
- **A release published by someone who controls the repository.** The update's digest comes from the same GitHub release as the download. It catches a damaged or swapped download, but not a bad release, and there's no signature check.
- **Images from any web address.** The page policy lets pictures and video load from anywhere, because you type in the address of a camera stream and the error guides show pictures from the wiki. Scripts are blocked, so the most a page can do is ask another site for a picture.
- **The public demo and product page.** The headers above come from the Deja Vu1 server. The pages on Cloudflare don't have them.
- **A used-up pairing code.** Five wrong tries end a code, so a device on the network can keep a code from working. It can't get in by guessing, because that takes about a million tries.

## Parts with rules of their own

- **Deja Vu1 on the printer itself.** On the U1 (`docs/on-printer.md`), the phone page has the same protections
  as on a computer, and the printer's root password is Snapmaker's standard one (`snapmaker`) unless you changed it. Anyone who
  knows it and can reach the printer can change what runs there, with or without Deja Vu1. `POST /api/on-printer/screen`
  only answers when the server runs on the printer, and only switches which screen the touchscreen shows.
  `POST /api/on-printer/stay` answers on the same terms and only starts or removes the one start-up file that brings
  Deja Vu1's screen back after a restart (it runs the install script's `stay` or `leave` step and nothing else).
- **Putting the screen on a printer from the app.** `GET /api/printer-screen` only reads: it tries ports 7125, 22 and 8000 on
  the address, looks for the screen files and reads what the last run found. `POST /api/printer-screen/run`,
  `POST /api/printer-screen/forget-key` and the older `POST /api/on-printer/install` answer only someone at the
  computer Deja Vu1 runs on (`_this_computer()`), and every other device gets 403. The address must match a strict
  pattern (no leading dash, no spaces or shell characters) and goes to `ssh` as one argument with no shell. The root
  password typed on the page stays in the server's memory for that one run: it is handed to this computer's own `ssh`
  through a small askpass helper in a private temporary folder that is deleted afterwards, and it is never written to a
  file, the data folder, a log, the job's answer or a tester report. The printer's key goes into Deja Vu1's own
  `printer-screen-keys` list on first use; a changed key stops the run until the person chooses **Trust the printer's
  new key** (a firmware update changes it). With the older terminal window, `ssh` asks for the password in that
  window instead.
- **Planned starts.** `GET /api/day-plan` only reads. `POST /api/day-plan/hours` saves two whole hours. A start time
  is accepted only within three days, and a planned start goes through the same gate as any queued start, never
  while the queue module is off, never on a printing printer, and never after another print ended there since
  planning (the bed may hold a part), and never more than half an hour after its time (it waits for you instead).
- **Screen looks.** A look is a small JSON file of colours and numbers. `dvscreen/looks.py`'s `clean()` checks every
  field on the computer and again on the printer, so a shared file can set only colours, a layout and two numbers.
  Sending keeps the look's text in Moonraker's database (namespace `dejavu1`, key `looks`, at most 40 looks), because a
  stock U1 refuses uploads to its config folder; the screen copies a look into `config/dejavu1/looks` only when its name
  is a plain `<name>.json`, it is under 64 KB and it reads as JSON. The delete route accepts only a `<name>.json`.
  Watch-only mode sends nothing.
- **The printer's screen from the computer.** `GET /api/screen-remote` and `GET /api/screen-remote/picture` only read
  two fixed file names in Moonraker's read-only `logs` folder. `POST /api/screen-remote/ask` writes one fixed key in
  Moonraker's database (namespace `dejavu1`, key `remote`): a random id, a number of seconds (ten minutes at most) and
  a look name that must be a built-in look or `custom-` followed by a look file name the look maker allows. The screen
  ignores anything it can't read, only ever switches its look and copies its own picture, and runs no command from it.
  An ask that was there when the screen started switches nothing. `POST /api/screen-remote/back` writes a random id under
  the key `back`; the watcher that runs while Snapmaker's screen is up (`onprinter/dvscreen/visit.py`) answers a new id by
  running the same `start.sh` that put the screen on, and nothing else. Watch-only mode and an update in progress send
  nothing.
- **Videos on the printer's screen (Play here).** The module starts off. When it is on, Deja Vu1 writes one key in each
  connected printer's Moonraker database (namespace `dejavu1`, key `player`): this computer's network address and a
  random key made at each start (`secrets.token_urlsafe`). `GET /api/screen-video/stream` answers only a request that
  carries that key (compared in constant time); a wrong or missing key is 403 and goes in the activity list as
  `video_key`. With "paired devices only" the key stands in for pairing on this one route, because the printer cannot
  pair; with "only this computer" the server listens on loopback and the printer cannot reach it at all. The video id
  must be one Snapmaker's error table links (a fixed list of YouTube ids) or one that a person sent from the Printer
  screen page since Deja Vu1 started, so the printer's key cannot be used to fetch any other video or address. Sending one
  (`POST /api/screen-video/play`, or `/try` for a test on the computer) takes a link to YouTube only, keeps its 11-character
  id and nothing else of it, and is open to the devices that may use the app. The printer reads the id from the key `video`. yt-dlp and FFmpeg run as separate programs with an argument list (no shell), one stream at a
  time, and FFmpeg is stopped when the printer hangs up. Captions are read only from a youtube.com address, at most
  1 MB. `GET /api/screen-video` only reports whether the tools are installed.

## What was checked

| What | How | Result |
|---|---|---|
| Who can use it, last seen, the activity list, revoke all, the port closing | `tests/test_security.py` against the real server | Passed |
| Page policy and headers on every page | `tests/test_security.py`, then `node tools/csp-check.js` in Chromium at 1366 and 390 px | No blocked script on 20 places and every part of every screen. An inline script and an inline handler written into the page are both refused. |
| The Settings, Security card | `node tools/security-check.js` in Chromium, light and dark, 1366 and 390 px | Passed, including a real mouse press that must not move the screen |
| Folders, markup and device names in a file name; zip bombs; oversize and garbled bodies; a flood of connections | `tests/test_security.py` | Passed |
| A print file that changes the printer's settings, the Console from another device, the command limit, Forget all keys | `tests/test_security_printer.py` against the real server and a stand-in printer | Passed. A deliberate break (leaving earlier copies alone) made the key test fail, so it checks what it says. |
| Where an update came from | `tests/test_app_updates.py` with stand-in releases | Passed |
| `GET` never changes anything | `tools/security-audit.py` | 128 routes, second round changed no file |
| Every kind of key in every file the app writes (13 December 2026) | `tests/test_security_keys.py`: an AI key, a printer key, a camera address with a password, the Home Assistant, Telegram and Discord tokens and a paired device are planted; every GET route is asked with and without demo data, keys are typed into forms, another device is refused, a tester note pastes the keys; then every file in the data folder, the tester report zip, a backup, the launcher window's lines and every answer are searched | Two leaks found and fixed (below). Each key now sits only in its own file, and a paired device's key is never on disk (only its hash). |
| A hostile print file (13 December 2026) | `tests/test_security_limits.py`: 15 files built to hurt a reader (an arc of radius 1e308, moves that overflow to infinity, a line of a million digits, 50,000 layers, 40,000 tools, a pause on every layer, a 3 MB picture, endless metadata) through the pre-flight scan, the twin's preview, the metadata and picture readers and the file view | Sound: no crash, every answer valid JSON with no NaN or Infinity, under a second each here, bounded in size. No change was needed. |
| The assistant's tools with hostile arguments (13 December 2026) | `tests/test_security_limits.py`: paths outside the data folder in every tool that takes a file name, a kept time-lapse's folder, a model built from an outside file, a second command hidden in a name or a typed command, values far out of range or of the wrong kind | One gap fixed (below). Every outside path was refused or read nothing; every out-of-range value was refused in words. |
| Static scan of `backend/` | Bandit 1.9.4, `bandit -r backend -ll` | 14 findings at medium or high. 2 were real and are fixed (below), 12 are explained in the code with a `nosec` note. None remains. The 97 low findings were reviewed one by one on 12 December 2026 (below). |

### What the audit found

The first round turned up these, and all of them are fixed:

1. **Backups carried paired-device key hashes**, and restoring an old backup could bring back a device that had been
   unpaired. They are left out now, and dropped from older backups when restored.
2. **A paired device could switch the lock off** for everyone. Only this computer can now.
3. **There was no limit on connections.** A device that opened thousands of them could use up a small computer's
   memory. The limit is 256.
4. **There was no script policy.** Pages now carry a Content-Security-Policy. Four inline handlers moved into a listener, and
   plugin panes became their own pages, because a frame built from text inherits the page's policy and its script
   would have been refused.
5. **A 3MF colour-swap plan was parsed without refusing declarations**, the one XML reader that skipped the check
   the others make.
6. **A notification address was opened without checking its scheme.** The saved address was checked, the call was
   not. It refuses anything but `http` and `https` now.
7. **Windows device names as file names** (`CON.stl`, `NUL.gcode`). They get a trailing `_`.
8. **Cross-site labels.** A request the browser labels `cross-site` is refused even when its `Origin` is missing.

The new key and limit checks found three more, fixed on 13 December 2026:

9. **A camera address with a password went to the page.** The list of printers you added (`/api/fleet/registry`)
   showed a camera address such as `rtsp://user:password@...` as it was saved. The page never needs the login, so the
   user name and password now show as dots there, in the printer address too. The server keeps the real address.
10. **A Telegram bot token pasted into a tester note was kept.** Tester mode hides keys of known shapes before it
    writes anything; a bot token (the bot's number, a colon, then the secret) was not one of them. It is now, in the
    browser and on the server.
11. **A typed command with a second line was joined into one.** The assistant may send only read-only G-code as text.
    A model that wrote `M117 hi` and `SAVE_CONFIG` on two lines had them joined into one display message: harmless, but
    not what it asked for. Text with more than one line is refused now, with the reason.

Checked and found sound: the library's file names, plugin file names, the printer-video path and root, saved
time-lapse names, backup file names and checksums, the model-link fetcher, and the camera and WebRTC addresses
(checked when saved).

### The 97 low findings of the scan, read one by one (12 December 2026)

`bandit -r backend` reports 97 findings of low severity and none above (it was 91 before the code grew). I read each
one in its file, and they come in seven kinds.

| Kind | Count | What they are | Verdict |
|---|---|---|---|
| `try`, `except Exception`, then `pass` or `continue` | 45 | 30 are a listener, a note or a record that must never break what it watches (the Tester's records, the activity list, a live-link listener, the console writing to a closed window). 9 are an optional extra that is fine to miss and is tried again (a safety copy, a camera picture, a firmware version, an auto-update round). 2 skip a printer that was removed or does not answer. 1 skips an unknown name in an old key file (the sweep after it blanks the file). 3 are in the key-forgetting code | 42 are fine as they are. **3 are a gap**: see below |
| `subprocess` without a shell, and its import | 18 calls, 2 by a short name, 11 imports | Every call passes a list, never a string for a shell. The program is a fixed name or one found by `shutil.which` on a fixed name (the AI programs, `git`, `tailscale`, a browser, `hdiutil`, `schtasks`, the system key-store programs), or it is the slicer program. A key goes to a key-store program on standard input, never in a command line. The short names (`explorer`, `open`, `xdg-open`) are the platform's own file manager, given a path from the slicer's own project list after a `.3mf` suffix check | Fine. The one program path a person can choose is the slicer's: its file name must contain "orca", and from this review only this computer may choose a different one (a finding, fixed) |
| `os.startfile` | 1 | Opens a `.3mf` project from the slicer's own list | Fine |
| `random` | 8 | Seeded generators for the demo, the sandbox and the Tester's sample data, and one question number in a DNS lookup. Pairing codes, device keys and every secret come from `secrets` | Fine |
| "hard-coded password" | 7 | Web addresses of a sign-in service, empty defaults for a token that is filled in later, and the mask shown instead of a saved key | False alarms |
| `xml.etree` import | 3 | Reads of a 3MF file's XML. Each reader refuses a `DOCTYPE` or `ENTITY` first (`plate_project._xml`, and the checks in `photo_studio.py`), so no entity can expand | Fine |
| `xml.sax.saxutils` import | 2 | Only `escape` and `quoteattr`, which write text and read nothing | Fine |

One of them was real, and it's fixed: **the slicer program's path could be changed from any device that was let in.** With
"any device on my network", a phone could point the slicer at any file on the computer whose name contained "orca", and
the next slice would run it. The file had to exist already and the name rule made it hard to use, but a program that the
computer runs is for the computer's own browser to pick. It is refused from another device now.

One isn't fixed yet: **Forget all keys does not say when the system key store refused.** `ai_vault.drop` ignores what
`security delete-generic-password` (macOS) and `secret-tool clear` (Linux) answer, so a key that those could not remove
stays in the person's own system key store while the screen says it was forgotten. The Deja Vu1 files are blank either
way. Reporting it needs the exit codes of both programs for "nothing there to delete", which were not checked on a real
Mac or a Linux desktop. Two nearby `except` blocks leave a failed ChatGPT sign-out and a failed printer re-link out of
the answer without saying so.

## Not done yet

- **A signature check for updates.** GitHub's digest shows that the file is the one GitHub published. It does not
  show who made it.
- **Keys kept by other programs.** Forget all keys asks Deja Vu1's own stores to let go. A sign-in made inside the
  Claude Code or ChatGPT program belongs to that program, so only the link to it is forgotten. The system key stores
  (Windows Data Protection, the macOS Keychain, the Linux keyring) are asked to remove the key; that was not run on
  Windows or macOS.
- **A slow, steady stream of commands.** The command limit is a fixed count in a short window, so it stops a flood
  and not a trickle.
- **Forget all keys and the system key stores.** It does not say when the macOS Keychain or the Linux keyring refused
  to remove a key (see the review above). The exit codes of `security delete-generic-password` and `secret-tool clear`
  for "nothing to delete" need a real Mac and a Linux desktop to check.
- **Windows and macOS.** All of these checks ran on Linux. The rule for Windows device names is only tested as logic.
- **The security tests use stand-ins,** a Host label for another device and a stand-in printer for yours. I haven't
  captured network traffic.

## Run the checks yourself

```bash
python3 -m unittest tests.test_security              # the server, the files and the headers
python3 -m unittest tests.test_security_printer      # G-code settings commands, the command limit, Forget all keys
python3 -m unittest tests.test_security_keys         # every kind of key planted, then searched for everywhere
python3 -m unittest tests.test_security_limits       # hostile print files and hostile arguments to the assistant's tools
node tools/csp-check.js                              # the app under its own page policy, in Chromium
node tools/security-check.js --shots out/            # the Security card, with pictures
python3 tools/security-audit.py                      # every GET route asked twice
pip install bandit && bandit -r backend -ll          # the static scan
```
