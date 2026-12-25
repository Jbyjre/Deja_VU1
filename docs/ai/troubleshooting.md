# Troubleshooting

Read this when: something does not start, will not open on a phone, will not connect to a printer, will not slice, or will not update.

How to use it: find the symptom, read the cause, give the person the fix. Each entry names where the fact comes from. If nothing here fits, ask the person to press **Settings > Updates > Version & updates > Copy a report for help** (the page offers it on a computer, not on a phone) and read the report with them before they share it. The report holds the version, start-up, checks, the printer link (keys blanked) and recent notes.

## It does not start or has stopped

| What the person sees | Cause | Fix |
|---|---|---|
| The browser says "Deja Vu1 isn't running right now", or the page stops answering | Deja Vu1 stops on its own 5 minutes after its last page closes, or the computer slept, or it was stopped | Open it from its icon or the launcher, or paste the install line from `install.md`. |
| The Start window says "Nothing answers at http://localhost:8000: Deja Vu1 isn't running" | It is not running | "Start it with the block below or its double-click launcher." |
| The Start window says "Something holds port 8000 but doesn't answer like Deja Vu1. It may be an older Deja Vu1 that is stuck, or another program" | A stuck older copy, or another program on the port | Paste the install line from `install.md`: it stops a stuck Deja Vu1 and starts a fresh one. When another program owns the port, Deja Vu1 moves to the next free one from 8001 to 8020 and says so. The reason is in `backend/data/logs/background.log`. |
| "Deja Vu1 needs Python 3.8 or newer: https://www.python.org/downloads/" | Python is missing or older | The install line and the double-click files get a private Python, so this shows only when that download failed or `start.py` was run by hand with an old Python. Paste the install line from `install.md` with the internet on. Linux can also use `sudo apt install python3` (Ubuntu, Debian, Mint, Raspberry Pi OS). |
| A blue "Windows protected your PC" box | SmartScreen on a file from the internet | **More info**, then **Run anyway**. Do not turn off Windows security. |
| macOS refuses the double-click | Gatekeeper blocks files from the internet | **System Settings > Privacy & Security**, scroll down, **Open Anyway**. The install line skips this step. Do not turn off macOS security. |
| macOS says "Possible malware, Paste blocked", or asks before pasting | macOS 26.4 and newer question commands copied from a browser into Terminal | **Paste Anyway**. |
| `start-linux.sh` opens as text | Unzipping can drop the executable mark (the install line sets it again) | In a terminal in the folder: `sh start-linux.sh`. |
| The dashboard stopped answering partway through a session | The server crashed or was ended | A supervisor restarts a crashed server by itself, a limited number of times. If it does not come back, paste the install line, then read `backend/data/logs/background.log` and `launcher.log`. |
| It closed while the person was away | Idle stop, as designed | `DEJAVU_IDLE_MINUTES` raises the wait; 0 means never. See `configuration.md`. |

## A phone cannot open it

Put the phone, the computer and the printer on the same trusted home network. Guest Wi-Fi can keep devices apart. On the computer press **Connect your phone** on the Overview and scan the code with the phone's camera: the code works for 10 minutes and once, and **New code** makes another.

| What the person sees | Fix |
|---|---|
| Nothing opens, or the connection times out | The computer must be awake with the launcher still running. The address needs `http://` and `:8000`. Try the address on the computer first. |
| Works on the computer, fails on the phone | Guest-network isolation, the computer's firewall (below), or a VPN changing the route. |
| Search results about routers | The address has a dot before the port (`192.168.1.20.8000`). A colon is needed: `192.168.1.20:8000`. If search results still appear, type `http://` in front. |
| `localhost` does not work on the phone | `localhost` on a phone means the phone. Use the computer's home-network address, not the printer's. |
| "Refused" or status 421 | The server does not recognise that host name. Use the computer's local IP address. For a custom domain, set `DEJAVU_ALLOWED_HOSTS` (see `docs/remote-access.md`). |
| Buttons answer 403 | The server refuses a command (a POST) that a browser marks as coming from another website, or whose Origin differs from the Host the server saw. This stops a web page the person visits from sending "cancel print" to a dashboard that has no login. Open the dashboard directly at its own address. Through a tunnel, keep the original Host header (cloudflared does by default; its `httpHostHeader` option moves it to `X-Forwarded-Host`, which the check also reads). Scripts and curl send no Origin and pass. |
| A command answers 429 and a number of seconds | The rate limit: one device cannot send commands faster than a person would. Wait that long. Emergency stop, Pause and Cancel are not held back. A script that is slowed down can start Deja Vu1 with `DEJAVU_RATE_LIMIT=0`. |
| It stopped working after the router restarted | The computer's address changed. Use the new one; reserving an address in the router prevents it. |
| The launcher cannot show an address | Windows: Settings > Network & internet > the active connection > Properties > IPv4 address. Mac: System Settings > Network > the active connection > Details > TCP/IP. Linux: `hostname -I` and pick the home-network one. A VPN can add more. |

Firewall, with the Windows or Mac firewall left on:

- Windows: mark the home connection Private; in Windows Security > Firewall & network protection > Allow an app through firewall, allow the Python program on **Private** networks only.
- Mac: System Settings > Network > Firewall > Options; allow incoming connections for Deja Vu1 and Python. "Block all incoming connections" prevents access.
- Linux with UFW: allow TCP port 8000 from the person's own subnet only, for example `sudo ufw allow proto tcp from 192.168.1.0/24 to any port 8000`. That subnet is an example and must be replaced with the person's real one.

Installing on a phone: Chrome on Android offers an app install only from a secure address (`https://`, `localhost`, or an address listed under `chrome://flags/#unsafely-treat-insecure-origin-as-secure`). On a plain home address it offers a shortcut. The fix is in `docs/getting-started.md` ("Install it on your phone"), or use a Tailscale or Cloudflare `https://` address. iPhone: Safari > Share > Add to Home Screen. Deja Vu1 does not cache printer readings or queue commands offline.

## A printer will not connect

Use the table in `connect-printer.md` ("What the app says when something is wrong"). Short answers:

- Find printers finds nothing: wake the printer and type its address. A different subnet, blocked discovery traffic or a nonstandard port can hide it.
- Connection refused. The printer may still be starting. Then check the IP and port; **Edit** on the printer corrects them.
- Unauthorized, or an API key prompt: press **Edit** on the printer under Printer > All printers and enter the username and password of its web page, or its API key. Do not disable authentication to remove the message.
- Empty readings: check that **Demo data** is off, which printer is selected, **Printer link** in Settings, and the connection error shown. With no connection there are no numbers, by design.
- Buttons are greyed out. Check whether Watch-only mode is on (a **Watch-only** label shows in the corner), whether a print is running (controls that could harm it are held, each with its reason), and whether the link was lost.
- A print is refused at Start. Confirm Print lists what is wrong and its line number. The person can read the list; **Print anyway** starts the job when they decide to. Do not press it for them.
- The U1 refuses a file name. A name with `#`, `*` or `;` cannot start; rename the file.

## Slicing problems

See `slicing.md`. The common ones: the engine is not installed or not ready (the Slicer's **Engine** card installs it; after an install a page reload clears "engine not ready" on very old copies), a missing library on Linux (`libwebkit2gtk-4.1-0` and `libegl1`), no ARM build for a Raspberry Pi, and a model bigger than the U1's 270 mm bed (the Slicer offers **Scale to fit**).

## An update did not take

- Safe to retry. A safety copy is made first, and the old version comes back on its own if the new one fails to start.
- "This copy was started without the double-click launcher, so it can't restart itself" (or "...update or repair itself") means the server was started with `python3 backend/app.py`. Close it and start Deja Vu1 with the launcher (`python3 start.py` or the double-click file), or paste the install line.
- Paste the install line from `install.md`. It also repairs a copy and keeps settings, printers and files.
- `backend/data/update-result.json` and `backend/data/logs/launcher.log` say what the last update did.
- The repository's history was rewritten on 23 December 2026, with every file the same. A clone made with git or GitHub Desktop before then shows "This copy has its own commits" under Settings > Updates. The person must not pull or push in GitHub Desktop. `docs/getting-started.md` has the one-time steps.
- 0.8.0's Install button crashed; a 0.8.0 copy needs the install line once.

## Reporting a bug

Ask the person to open an issue at https://github.com/Jbyjre/Deja_VU1/issues. They should read anything before attaching it: reports and diagnostics can name the printer's address on their network and their file names. They do not contain API keys. Tester mode is off unless the person switches it on in Settings; it keeps notes of errors and slow buttons on that computer only and does not send them, so a report reaches anyone only if the person attaches it to an issue themselves.
