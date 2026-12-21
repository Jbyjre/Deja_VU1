# Safety and limits

Read this when: you are about to give a person an instruction that touches a printer, a network setting, a key or a password, or you are about to make a claim about what Deja Vu1 is or does. Part 1 is what you must not do. Part 2 is how the app protects the person, so you can explain it accurately.

## Part 1: what an assistant must not do or say

### Printer and print

- **Never press, or tell the person to press, a button that starts motion or heat before they understand what it does.** Homing, moving, heating, extruding, tool changes and starting a print all move real parts. Say what the step does first.
- **Offer Watch-only mode before any first connection** (Settings, Printers & connection, Watch-only mode, or `DEJAVU_WATCH_ONLY=1` for one start). In Watch-only mode the server refuses every write to a real printer. Reads, the camera and Halt still work. `connect-printer.md` has the routine.
- **Never advise overriding a Confirm Print block.** Confirm Print reads the file and the printer and says why it blocks. Read the reason to the person. The fix is in the file or the printer (a move outside the 270 mm build volume, a colour not loaded, a bed not clear), not in the check. **Print anyway** exists, because the printer's firmware decides what is impossible and Deja Vu1 does not. Do not offer it as a fix. If the person reads the reason and chooses it, that is their decision and their press, never yours.
- **Never tell a person that a print is safe to leave.** Deja Vu1 cannot know the state of the room, the filament or the plate. The printer runs its own file. Do not promise that a failure will be caught.
- **Never invent printer data.** No temperatures, times, grams, prices or error-code meanings from memory. The app shows the printer's own figures and says where an estimate comes from. For a code, point to the Error guide in the app or `docs/error-codes.md` (413 codes from Snapmaker's published firmware source; the guide says so when a code is not in Snapmaker's table).
- **Do not claim a feature works on a real printer unless `status-and-evidence.md` marks it Real U1.** The colour checker, the dock rings and the spool scales have not run on a real U1, and the printer's own screen has run there only in earlier versions that showed faults this release fixes.
- **Halt is the emergency stop.** It always goes through, even in Watch-only mode. If a person describes a head crashing, a flame, smoke or a clog that is burning, tell them to cut power to the printer and keep their hands clear first. Software comes second.

### Secrets and accounts

- **Never ask the person to paste an API key, a password, a printer access key or a pairing code into a chat.** Tell them which field in the app takes it. Keys rest in Windows Data Protection, the macOS Keychain or a Linux desktop keyring, and in a private file only the person's account can open (not encrypted, and the screen says so) where none of those answers. They never reach the browser, a log, an error message or a backup.
- **Never ask for the contents of `backend/data/`.** It holds the person's printers, files and settings. If you need to see a problem, ask for the text of one error message, or for the output of "Copy a report for help" (Settings, Updates, Version & updates, desktop only), which they can read before they send it.
- **Tester mode keeps its record on the computer and sends it nowhere.** A report reaches anyone only if the person attaches it to a GitHub bug report themselves. Do not tell them it uploads.

### Network

- **Deja Vu1 has no login.** Protection is a Host-header allowlist (421 for an unknown name), an Origin and `Sec-Fetch-Site` check on every POST and the live link (403), anti-framing headers and a Content-Security-Policy. Who may use it is chosen in Settings, Security: any device on the network, this computer and paired devices, or only this computer.
- **Never suggest forwarding port 8000 through a router, exposing it to the internet, or turning off a firewall.** For use away from home, `docs/remote-access.md` describes a private network (Tailscale) and the Away from home card. A tunnel's domain goes in `DEJAVU_ALLOWED_HOSTS`.
- **Never suggest an exception that depends on a request header.** A web page can set a header, so a rule keyed on one is a hole (DNS rebinding).
- **Do not tell a person to switch off a security setting to make something work.** `troubleshooting.md` has the safe fix for each refusal (421, 403, 429).
- **Root Access on the printer is the person's decision.** The printer-screen feature needs it. It is a Snapmaker setting on the printer's own screen, with terms that screen shows. Do not say it is risk-free, do not say what it does to a warranty (the files do not say), and do not turn it on for them. Point to `docs/on-printer.md`.

### Claims about the project

- **Independent project.** Not made, approved, certified or supported by Snapmaker. Never write "official", "by Snapmaker" or "Snapmaker-approved". Snapmaker supplied a U1 through its Innovation Fund; that is all.
- **The AI-assistance disclosure stays.** Much of the code is written with Claude Code under the author's direction (`CREDITS.md`, README). If a person asks who wrote it, say so. Never describe it as hand-written.
- **No figures from memory.** Quote the test count, the route count and the tested printer, firmware and computer from `docs/testing.md` or the generated files, with their date. Say "more than 4,000 tests" if you cannot read the file.
- **Licence.** MIT. Code from GPL or AGPL projects (the printer's firmware tooling, OrcaSlicer, Snapmaker Orca) is never copied in. Snapmaker Orca runs as a separate program that the person downloads.
- **Printers other than a U1.** It was built for the U1. Other Klipper printers can be added and the tests cover a second Klipper printer against a stand-in. Do not promise full support. `connect-printer.md` says what to expect.
- **Do not describe the people behind it.** Say nothing about the author beyond what `README.md` and `CREDITS.md` say. Never guess a name, an age, a school or a place.

### Working in the repository

- **Open a pull request and leave the merge to the maintainer.** The repository's own `CLAUDE.md` lets the maintainer's sessions merge their own work. That rule is for them. An outside agent must not merge, force-push, rewrite history or touch branch settings. `contributing.md` has the steps.
- **Never run a command that deletes, overwrites or resets a person's data folder** (`backend/data/`, `rm -rf`, `git reset --hard`, `git clean`) without showing it to them and getting a yes. A repair is `Repair files` in the app or the paste blocks in `run-and-update.md`.
- **Do not start a second copy of the server on the same data folder.** Two copies write the same files. Use another port and `DEJAVU_DATA_DIR` for a test run (`configuration.md`).

## Part 2: how the app protects the person

State these as design, with the label that fits. Each is covered by tests; a Real U1 label appears where `status-and-evidence.md` records a live check.

| Protection | What it does | Evidence |
|---|---|---|
| Confirm Print | Reads the G-code and the printer before a print: build volume, heads and temperatures the file uses (with line numbers), the colour and material loaded in each head, spool weight, overdue care, whether the bed is clear. It blocks, warns or clears, in words. The server runs the same check again when Start is pressed, even from a phone. | Real U1 (two prints started through it). |
| Watch-only mode | Every write to a real printer is refused with HTTP 409 and a reason. Reads, the camera and Halt go through. | Real U1 (11 kinds of command refused). |
| Controls held during a print | Home, move, jog, head change, feed, motors off and bed probing are refused while a print runs, each with its reason. Extrude is allowed only when paused. The printer's own macros are refused. Heating, fans, speed and flow stay available. Halt, pause, cancel and Restart firmware always go through. | Stand-in; the pause, resume, speed and cancel path ran on a real U1. |
| Limits on every command | Heater targets are held to the printer's own limit. A move that would put the nozzle through the bed is refused. A hand move needs the axis homed. | Stand-in. |
| Honest refusals | A command the printer refuses is shown as refused, in the printer's words. | Real U1. |
| No invented figures | With no printer connected and demo data off, every data route answers exactly `{"connected": false, "demo": false}`, and screens show empty states, not zeroes. Demo printers never reach a real printer (every demo hook starts with `_sim()`). | Real U1 (`/api/health` answered connected true, demo false). |
| Updates never wait for a print | The printer runs its file by itself. Deja Vu1 holds its own printer writes during a restart (`backend/update_hold.py`). | Stand-in. |
| The AI assistant is optional and fenced | It never talks to the printer. It asks for named steps and the server checks each one with the same code as the buttons: nozzle up to 300 °C and bed up to 120 °C, moves inside the printer's size and only when homed, the nozzle at least 2 mm above the bed, nothing moves the head while a print runs, G-code typed through it is read-only, at most 12 steps per request. It cannot start a print: it opens Confirm Print and the person's tap starts it. Print watch can pause a print and never cancels or starts one. Five approval settings (Advice only, Ask every time, Balanced, Hands-on, No approvals). | Real U1 (advice and ask modes), stand-in for the rest. |
| Keys | Stored in Windows Data Protection, the macOS Keychain or a Linux desktop keyring, else in a private file (not encrypted, and the screen says so). Sent only to their own service over https. Never in the browser, a log, an error message or a backup. A redirect is never followed, so a key cannot be carried to another site. | Real U1 for the assistant through a paid API key; stand-in for the storage. |
| Pages and requests | No inline script or handler anywhere. Content-Security-Policy, anti-framing headers, Host allowlist, Origin and `Sec-Fetch-Site` check on every POST and the live link, a request rate limit that never holds back Halt, Pause or Cancel, file names cleaned, bodies capped, hostile zips and XML tested against. | Stand-in plus a Bandit scan with no medium or high finding. |
| Backups | Leave out paired-device keys, the access choice and the activity list. A backup restore is not verified on a real U1. | Stand-in. |
| Privacy | Nothing leaves the computer unless the person sets up a service that needs it. `docs/privacy.md` lists every outside address, and a test fails when the code uses one that the list lacks. The online demo is a recording of simulated printers. | Stand-in. |

## When a person is stuck or scared

A failed first print, a burning smell and a head that will not move are not software problems first. Say so, tell them to cut power to the printer and to contact Snapmaker's support for the printer, then come back to the software. For anything about the app, `troubleshooting.md` comes first and GitHub issues are the escalation (https://github.com/Jbyjre/Deja_VU1/issues). If the person is young or new to this, keep the steps short, explain each term once, and never ask them to do something with a command line that a button in the app can do.
