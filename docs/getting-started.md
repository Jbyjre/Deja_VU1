# Your computer runs it. Your phone opens it.

Deja Vu1 runs on your own Windows, Mac or Linux computer, including a suitable
Raspberry Pi with Python 3.8 or newer. Keep that computer awake. Nothing is
installed on the printer. A phone is another screen for the same dashboard.

```text
Computer running Deja Vu1 ── home network ── U1 printer
           ▲
           │ http://COMPUTER-ADDRESS:8000
           │
      Phone browser
```

The [public website](https://deja-vu1.jmath1110.workers.dev/?demo) plays a
recording of simulated printers. It cannot connect to or control your printer.
You need your own running copy for real readings.

## On my computer

1. **Download and double-click.** Download **[Deja_VU1.zip](https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip)**, unzip it
   and move the **Deja_VU1** folder into Documents. Keep this folder: your saved
   settings and files live inside it, in `backend/data/`. Then open it and
   double-click the file for your computer:

   - **Windows:** `start-windows.bat`. With no Python yet, the window offers to
     install it with winget, Windows' own installer. If a blue "Windows protected
     your PC" box appears, press **More info**, then **Run anyway**.
   - **Mac:** `start-mac.command`. The first time, macOS blocks a file from the
     internet: open **System Settings › Privacy & Security**, scroll down, press
     **Open Anyway** and confirm. If it offers the command line developer tools,
     press **Install**: they include Python. The Terminal block in step 2 skips
     the Privacy & Security step.
   - **Linux or Raspberry Pi:** `start-linux.sh`. If it opens as text, open a
     terminal in the folder and run `python3 start.py`.

   Do not turn off your computer's security to open it.

2. **Or paste a few lines.** They download the newest release into your
   Documents folder and start it.

   **Windows:** open **PowerShell** (Windows key, type `PowerShell`, Enter). If
   you have no Python yet, paste `winget install -e --id Python.Python.3.12`
   first, wait, then close and reopen PowerShell. Then paste:

   ```powershell
   $ProgressPreference = 'SilentlyContinue'
   $dest = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Deja_VU1'
   Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip' -OutFile "$env:TEMP\dejavu1.zip"
   Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force
   Set-Location $dest
   if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } else { python start.py --background }
   ```

   **Mac, Linux or Raspberry Pi:** open **Terminal** (on a Mac: Cmd + Space, type
   `Terminal`, Enter) and paste:

   ```bash
   curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip
   python3 -m zipfile -e /tmp/dejavu1.zip ~/Documents/Deja_VU1 && chmod +x ~/Documents/Deja_VU1/*.command ~/Documents/Deja_VU1/*.sh
   cd ~/Documents/Deja_VU1 && python3 start.py --background
   ```

   If a Mac says the `python3` command needs the command line developer tools,
   click **Install**, wait, and paste the block again. Running a block again
   later repairs the app and keeps your settings.
3. **With GitHub Desktop:** **File → Clone repository → URL**, paste
   `https://github.com/Jbyjre/Deja_VU1`, then double-click the launcher in the
   folder. Settings › Version & updates updates a cloned copy too.
4. Your browser opens [the local dashboard](http://localhost:8000). Deja Vu1 runs
   without a window: the window that opens says when it is ready and can then be
   closed. It stops by itself once no page has been open for 5 minutes and
   nothing is under way, and it never starts with the computer. To open it again,
   double-click the launcher. The launcher also prints **From a phone**, followed
   by your computer's home-network address, and, where the console can draw it, a
   QR code of it for the phone's camera.
5. Follow **Set up & help**, or skip and replay it from **Settings**. Your
   optional name stays only in this browser, on this device. It is never sent
   to the dashboard server; delete it in Settings. It does not sync to a phone.
6. Choose **Connect my printer**. This turns demo data off. Press **Find printers**,
   select a result and **Test and connect**. Discovery checks local network
   announcements and the usual Moonraker port on the computer's local subnet;
   it cannot find every printer across different networks.
7. If no result appears, get the printer's IP address from its screen or your
   router's device list and type it into **Printer address**, for example
   `192.168.1.50`. An IP address is a device's address on the network: four numbers
   from 0 to 255 with dots between them. A shorter one is refused with a reason,
   because the computer would read it as a different device. Deja Vu1 adds
   `http://` and the port (`:7125`) itself, and the full form
   `http://192.168.1.50:7125` works too. **Continue** connects an address you
   typed but did not test yet; if that fails, it says why, and pressing
   **Continue** a second time skips the printer so you can add it later under
   **Printers**. Enter the printer's API key only if it requires one; this is its
   access key. Test the connection. Do not share the key in screenshots or bug
   reports.
8. Wait for **Connected**, with **Demo data** off. Check that temperatures and
   print status match the printer. A successful connection test is not proof
   that every printer function works. Start with the watch-only checks in
   [first connection](first-connection.md).

You can also add or edit printers under **Printers → Add a printer**. Adding a
printer does not start a print. To explore first, choose **Try the demo**;
simulated figures are labelled and simulated commands cannot control a real U1.

## On my phone at home

1. Leave Deja Vu1 running and the computer awake. Put the phone, computer and
   printer on the same trusted home network. Avoid guest Wi-Fi, which can keep
   devices apart.
2. **The easy way: scan a code.** On the computer, press **Connect your phone**
   on the Overview (it is also in Settings › Phone & away and in setup). A QR
   code appears. Open the phone's **Camera**, point it at the code and tap the
   link that pops up. The dashboard opens on the phone and the phone pairs
   itself; the computer shows "connected and paired". The code works for 10
   minutes and only once; **New code** makes another. The launcher window
   draws the same address as a code too, when the console can.
3. **Or type it.** On the phone open Safari (iPhone) or Chrome (Android) and type
   the address the sheet (or the launcher's **From a phone** line) shows, for
   example `192.168.1.20:8000`. Use a **colon** before the port number, not a
   dot: `192.168.1.20.8000` is not an address, so the phone searches the web and
   shows unrelated pages about routers. If search results appear anyway, type
   `http://` in front. **Use the computer's address, not the printer's.**
   `localhost` on your phone means the phone itself, so it will not reach your
   computer.
4. If the launcher cannot find an address: Windows → Settings → Network &
   internet → your active connection → properties → IPv4 address; Mac → System
   Settings → Network → your active connection → Details → TCP/IP; Linux → your
   desktop's network connection details, or run `hostname -I` and choose the
   address belonging to your home network. Several addresses can appear if
   you have a VPN. These OS screens vary by version.
5. Select your real printer and leave **Demo data** off on this browser too.
   The phone shares server settings, files and printers; browser preferences
   such as the name, selected printer and demo choice are separate.
6. To put it on the home screen, open **More → Install app** on the phone. It
   shows the steps for that phone, below.

### Install it on your phone

**Why Android first offers only a shortcut.** Chrome installs a website as an
app only from a secure address: `https://` with a valid certificate, `localhost`,
or an address you list in Chrome's own setting **Insecure origins treated as
secure**. That rule is in Chrome's source code
(`components/webapps/browser/installable/installable_evaluator.cc`, and the
`unsafely-treat-insecure-origin-as-secure` entry in `chrome://flags`, offered on
Android too). Your phone opens Deja Vu1 at a plain home-network address such as
`http://192.168.1.20:8000`, so Chrome's **Add to Home screen** makes a shortcut
that opens in a browser tab.

**The fix, once per phone (Android, Chrome):**

1. On the phone, open **More → Install app** in Deja Vu1. It shows the two
   things to copy.
2. Paste `chrome://flags/#unsafely-treat-insecure-origin-as-secure` into
   Chrome's address bar and open it.
3. Under **Insecure origins treated as secure**, paste the dashboard's address
   exactly as the phone opens it (for example `http://192.168.1.20:8000`, with
   `http://` and the port), and set it to **Enabled**.
4. Tap **Relaunch**, come back to Deja Vu1 and press **Install Deja Vu1** (or
   Chrome's menu ⋮ → **Add to Home screen** → **Install**).

This trusts only that one address, your own computer on your own Wi-Fi. If the
computer's address changes, add the new one the same way.

**Without the setting:** open Deja Vu1 through an `https://` address, such as
Tailscale Serve or a Cloudflare Tunnel ([remote access](remote-access.md)).
Chrome can install from those directly.

**iPhone:** Safari → **Share → Add to Home Screen**; enable **Open as Web App**
if offered. [Apple's instructions](https://support.apple.com/guide/iphone/iphea86e5236/ios).

A PWA is a website that can install with an app-like window; full install
support and the offline page require a secure address as above.
Deja Vu1 includes an app manifest, icons and a service worker, the small browser
script that supplies its offline page. It **does not cache printer readings or
queue commands offline**. A previously loaded secure installation shows a
“dashboard is offline” page if the server cannot be reached; it cannot control
anything until reconnected. Browser installation rules vary.
[Browser requirements](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable).

**Pairing is optional device bookkeeping, not a login or a step needed to open
the dashboard** (scanning the code just does it for you). Anyone with network access to this dashboard
can operate it. Use the remote guide below for access away from home.

## On my phone away from home

1. Install [Tailscale](https://tailscale.com/download) (free) on the computer
   running Deja Vu1 and on your phone, signed in to the same account.
2. On the computer: **Settings › Phone & away › Turn on Away from home**.
3. Point the phone's camera at the code it shows. Deja Vu1 opens on the phone
   at a private `https://…ts.net` address that works on any network while
   Tailscale is connected. **More → Install app** keeps it on the home screen.

Tailscale itself is a separate app; Deja Vu1 runs its commands for you and
never makes the dashboard public. Details, and the Cloudflare Access
alternative: [the private remote-access guide](remote-access.md). Never forward
the dashboard's port through your router: the app has no login.

## If the phone cannot open it

| What you see | What to do |
|---|---|
| Nothing opens, or connection timed out | Check the computer is awake, the launcher is still open and the address has `http://` and `:8000`. Try the address on the computer first. Check both devices are on the same home network. |
| Works on computer, fails on phone | Check guest-network isolation and the computer's firewall, below. A VPN can change which network route is used. |
| “Refused” / status 421 | The server does not recognise that host name. Use the computer's local IP; for a custom remote domain follow `DEJAVU_ALLOWED_HOSTS` in the remote guide. |
| Find printers finds nothing | Wake the printer and enter its address manually. A different subnet, blocked discovery traffic or a nonstandard port can hide it. |
| Connection refused | Check the IP and port; Moonraker might not be running there. |
| API key / Unauthorized | Supply the printer's actual key. Do not disable authentication just to make the message disappear. |
| Empty readings | Check **Demo data**, the selected printer, **Printer link** in Settings and the connection error shown. No connection means no invented readings. |
| Phone stopped working after a router restart | The computer's IP may have changed. Use its new address; a reserved address in your router can prevent future changes. |

### Allow the app through the firewall

- **Windows:** mark your trusted home connection Private. In Windows Security →
  Firewall & network protection → Allow an app through firewall, allow the Python
  executable running Deja Vu1 on **Private** networks. Keep the firewall on and
  leave Public unchecked. [Microsoft's guidance](https://support.microsoft.com/en-us/windows/security/firewall/risks-of-allowing-apps-through-windows-firewall).
- **Mac:** if the firewall is enabled, System Settings → Network → Firewall →
  Options; allow incoming connections for the Python program. “Block all incoming
  connections” can prevent access. [Apple's guidance](https://support.apple.com/en-ie/guide/mac-help/mh34041/mac).
- **Linux:** firewall tools vary. On Ubuntu with UFW enabled, permit TCP port
  8000 **from your actual home subnet only**. For a `192.168.1.0/24` network the
  command is `sudo ufw allow proto tcp from 192.168.1.0/24 to any port 8000`.
  That address is an example, not a value to paste on a different network.
  [Ubuntu's guidance](https://ubuntu.com/server/docs/firewalls/).

The server's own address checks permit local IPs and familiar local host names;
they do not replace your firewall or a remote login.

## In its own window: the desktop app

You can keep Deja Vu1 out of your browser tabs. Open **Settings › Updates › Desktop app**:

- **Install Deja Vu1** turns it into an app with its own window and an icon in
  the Start menu or Dock. This works in Chrome and Edge on the computer that runs
  Deja Vu1 (the `http://localhost:8000` address). Safari on macOS Sonoma or newer
  uses **File → Add to Dock**. Firefox cannot install websites as apps.
- **In its own app window** makes the launcher open Deja Vu1 in a window with no
  tabs or address bar, using Edge (included with Windows) or Chrome. It applies
  the next time you start the launcher.

The launcher window still runs the dashboard. Keep it open; closing only the app
window leaves the dashboard running for your phone.

## Updating

Every change merged on GitHub becomes a new numbered release, so updates come
small and often. Your settings, printers and files are never part of one, a
safety copy comes first, and the old version comes back if the new one fails
to start.

1. **In the app:** **Settings › Updates › Check for updates**. When a newer
   version is found, press the install button that appears (**Install update & restart**). Tick **Look for updates by itself** to have it check every hour;
   the glass orb in the bottom-right corner tells you. Start Deja Vu1 with its
   launcher. A print that is running does not matter: the printer runs its file
   by itself, and Deja Vu1 sends it nothing while it restarts.
2. **One paste**, when the button can't help (0.8.0's Install button has a bug,
   so 0.8.0 copies need this once). It stops Deja Vu1 in Documents, installs the
   newest release over it and starts it again.

   **Windows:** open a new **PowerShell** window and paste:

   ```powershell
   $ProgressPreference = 'SilentlyContinue'
   $dest = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Deja_VU1'
   try { Invoke-RestMethod -Method Post 'http://localhost:8000/api/app/stop' -Body '{"for_update":true}' -ContentType 'application/json' -TimeoutSec 5 | Out-Null; Start-Sleep 2 } catch {}
   Get-CimInstance Win32_Process -Filter "Name LIKE 'python%'" | Where-Object { $_.CommandLine -like '*Deja_VU1*app.py*' } | ForEach-Object { $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($_.ParentProcessId)"; if ($p.CommandLine -like '*start.py*') { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }; Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
   Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip' -OutFile "$env:TEMP\dejavu1.zip"
   Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force
   Set-Location $dest
   if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } else { python start.py --background }
   ```

   **Mac, Linux or Raspberry Pi:** open a **new** Terminal window and paste:

   ```bash
   curl -s -o /dev/null -X POST -H 'Content-Type: application/json' -d '{"for_update":true}' http://localhost:8000/api/app/stop; sleep 2; pkill -f 'Deja_VU1/backend/app.py'
   curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip
   python3 -m zipfile -e /tmp/dejavu1.zip ~/Documents/Deja_VU1 && chmod +x ~/Documents/Deja_VU1/*.command ~/Documents/Deja_VU1/*.sh
   cd ~/Documents/Deja_VU1 && python3 start.py --background
   ```

   The same blocks are in **Settings › Updates › Update or repair with a
   command**.
3. **GitHub Desktop copies:** **Fetch origin**, then **Pull origin**, then start
   the launcher again. If it says you changed files, read the list; **Discard
   changes** is usually right. Your settings live in `backend/data/`, which git
   never lists. Once the project's history has been rewritten (the CHANGELOG
   gives the date), a copy cloned before then follows the one-time steps
   [below](#installed-with-git-or-github-desktop-before-the-history-rewrite)
   instead of pulling.

**Look after this copy** in the same card can also **Restart** the dashboard,
**Repair files** (put the published app files back, data untouched), make a
**Safety copy now** and **Stop** Deja Vu1.

The built-in **app-data backup** (Settings) includes settings, library files and
per-printer records, with validated recovery into a separate copy. Make one
before your first update. It excludes printer firmware and external
engines/presets; see [backup and recovery](backup-and-recovery.md).

### If Deja Vu1 won't open

Your browser says "Deja Vu1 isn't running right now", or the dashboard stopped
answering? Paste one block. It starts Deja Vu1 in Documents if it isn't
running, then that window shows **Deja Vu1 is ready and fully working**, or what
is wrong and the next block to paste. Then close the window if you like: Deja Vu1
keeps running while you use it and stops by itself a few minutes after its last
page closes. It never starts with the computer.

   **Windows:** open a new **PowerShell** window and paste:

   ```powershell
   $dest = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Deja_VU1'
   if (-not (Test-Path "$dest\start.py")) { $ProgressPreference = 'SilentlyContinue'; Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip' -OutFile "$env:TEMP\dejavu1.zip"; Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force }
   Set-Location $dest
   if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } elseif (Get-Command python -ErrorAction SilentlyContinue) { python start.py --background } else { Write-Host 'Deja Vu1 needs Python 3.8 or newer: https://www.python.org/downloads/' }
   ```

   **Mac, Linux or Raspberry Pi:** open a new Terminal window and paste:

   ```bash
   [ -f ~/Documents/Deja_VU1/start.py ] || { curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip && python3 -m zipfile -e /tmp/dejavu1.zip ~/Documents/Deja_VU1 && chmod +x ~/Documents/Deja_VU1/*.command ~/Documents/Deja_VU1/*.sh; }
   cd ~/Documents/Deja_VU1 && python3 start.py --background
   ```

If that window still shows a problem, paste the update block above: it also
repairs a copy, putting fresh app files in place. Your settings, printers and
files stay.

## Installed with git or GitHub Desktop before the history rewrite?

The internal marketing and planning folders moved to a private repository on
27 October 2026. The project's history on GitHub is still to be rewritten so
the old saved versions don't carry them either; the CHANGELOG will give the
date. Until then, git and GitHub Desktop copies update as usual.

After the rewrite, every saved version (commit) has a new ID, so a copy made
with git or GitHub Desktop before it can't update the usual way. **Settings →
Version & updates** says "This copy has its own commits", and GitHub Desktop
offers to pull and push at the same time. Don't pull or push there: that would
merge the old history back into your copy.

Copies installed from the ZIP or with the one-paste blocks are not affected.

Do this once. Your settings, printers and files in `backend/data/` stay put.

**If git works in a terminal** (Mac, Linux, or Windows with Git installed),
close Deja Vu1, open PowerShell or Terminal in your `Deja_VU1` folder and run:

```text
git fetch origin
git reset --keep origin/main
```

`git reset --keep` moves your copy onto the new history. It removes the moved
folders, leaves `backend/data/` alone, and stops without changing anything if
it would overwrite a file you edited by hand. Then start the launcher again.

**With GitHub Desktop only:**

1. Close Deja Vu1.
2. Copy the `data` folder from `backend/` in your `Deja_VU1` folder to a safe
   place, such as your desktop.
3. In GitHub Desktop choose **Repository → Remove** and tick the box that also
   moves the folder to the Recycle Bin (Trash on a Mac).
4. Choose **File → Clone repository**, pick `Jbyjre/Deja_VU1` and clone it to
   the same place.
5. Copy your saved `data` folder back into `backend/` in the new folder.
6. Start the launcher.

The terminal steps were tested on Linux against a rehearsal of the rewrite.
The GitHub Desktop steps have not been tried on Windows or macOS.

## Questions

**Is it free?** Yes, MIT licensed, with nothing to buy and no account.

**Do I need to install anything on the printer?** No. Deja Vu1 talks to Moonraker, which every U1 already runs. The
printer's own screen is an extra you choose.

**Does it replace Snapmaker Orca?** It can slice with the Snapmaker Orca engine. Keep slicing in Orca if you like:
open the file in Deja Vu1, or use the plugin in [`orca-plugin/`](../orca-plugin/README.md).

**Does it work with other printers?** Any Klipper printer with Moonraker adds the same way. The plate, twin and checks
are made for the U1.

**Can it break my printer?** It sends ordinary Klipper commands and checks them first: heater limits, the printer's
size, no moves before homing. Watch your first prints, as with any new tool. [Terms of use](terms.md)

**Who made it?** One maker, writing with an AI coding assistant, with help from U1 owners who test it.

## What has been tested

Deja Vu1 has been tested on a real Snapmaker U1 with stock firmware 2.1.2, from a
Windows computer, including a two-colour print that ran to the end. Every release also runs the automated suite on Linux, with
the launcher, updates, rollback and git-copy updates exercised against real
processes and real git repositories, and macOS start-up runs with stand-ins. The dated record of
what ran where is [testing.md](testing.md).
