# Getting started

Deja Vu1 runs on your own computer: Windows, a Mac, Linux, or a Raspberry Pi with Python 3.8 or newer. That computer talks to the U1
over your home network and has to stay awake while you use it. Your phone doesn't need an app, because it just opens the same page.
Nothing gets installed on the printer unless you choose [the custom UI](on-printer.md).

If you only want to look around, [the online demo](https://deja-vu1.pages.dev/?demo) has three made-up printers in it. It can't
connect to yours, so for real readings you need your own copy.

## On my computer

1. Download **[Deja_VU1.zip](https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip)**, unzip it and move the
   **Deja_VU1** folder into Documents. Keep that folder, because your settings and files are saved inside it, in `backend/data/`.
   Then open it and double-click the file for your computer:

   - **Windows:** `start-windows.bat`. If you don't have Python yet, it offers to install it with winget, which is Windows' own
     installer. If a blue "Windows protected your PC" box comes up, press **More info**, then **Run anyway**.
   - **Mac:** `start-mac.command`. The first time, macOS blocks it because it came from the internet. Open **System Settings ›
     Privacy & Security**, scroll down, press **Open Anyway** and confirm. If it offers the command line developer tools, press
     **Install**, since Python comes with them. The Terminal block in step 2 lets you skip the Privacy & Security part.
   - **Linux or Raspberry Pi:** `start-linux.sh`. If it opens as text, open a terminal in the folder and run `python3 start.py`.

   You never need to turn off your computer's security for this.

2. You can also paste a few lines, which download the newest release into Documents and start it.

   **Windows:** open **PowerShell** (press the Windows key, type `PowerShell`, press Enter). If you don't have Python yet, paste
   `winget install -e --id Python.Python.3.12` first, wait for it to finish, then close PowerShell and open it again. Then paste:

   ```powershell
   $ProgressPreference = 'SilentlyContinue'
   $dest = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Deja_VU1'
   Invoke-WebRequest 'https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip' -OutFile "$env:TEMP\dejavu1.zip"
   Expand-Archive "$env:TEMP\dejavu1.zip" -DestinationPath $dest -Force
   Set-Location $dest
   if (Get-Command py -ErrorAction SilentlyContinue) { py -3 start.py --background } else { python start.py --background }
   ```

   **Mac, Linux or Raspberry Pi:** open **Terminal** (on a Mac, Cmd + Space, type `Terminal`, press Enter) and paste:

   ```bash
   curl -fL -o /tmp/dejavu1.zip https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip
   python3 -m zipfile -e /tmp/dejavu1.zip ~/Documents/Deja_VU1 && chmod +x ~/Documents/Deja_VU1/*.command ~/Documents/Deja_VU1/*.sh
   cd ~/Documents/Deja_VU1 && python3 start.py --background
   ```

   If a Mac says that `python3` needs the command line developer tools, click **Install**, wait, and paste the block again. You can
   run a block again later to repair the app, and it keeps your settings.
3. If you use GitHub Desktop, go to **File → Clone repository → URL**, paste `https://github.com/Jbyjre/Deja_VU1` and double-click
   the launcher in the folder. A copy like that can also be updated from Settings › Version & updates.
4. Your browser opens [the app](http://localhost:8000). The black window tells you when it's ready, and then you can close it,
   because Deja Vu1 keeps running without it. It stops by itself once no page has been open for 5 minutes and nothing is still going
   on. It never starts with the computer, so to open it again you double-click the launcher. The window also shows a **From a phone**
   address and, if it can draw one, a QR code of it.
5. Go through **Set up & help**, or skip it and run it later from **Settings**. If you type your name there, it stays in this
   browser on this device. It's never sent to the server, it doesn't show up on your phone, and you can delete it in Settings.
6. Choose **Connect my printer**, which turns demo data off. Press **Find printers**, pick yours and press **Test and connect**. It
   listens for printers announcing themselves and tries the usual Moonraker port (Moonraker is the part of the U1 that other programs
   talk to) on your own network. A printer on a different network won't show up.
7. If nothing shows up, look up the printer's IP address on its screen or in your router's list of devices, and type it into
   **Printer address**. It's four numbers from 0 to 255 with dots between them, such as `192.168.1.50`. Deja Vu1 refuses a shorter one
   and says why, because the computer would read it as a different device. It adds `http://` and the port (`:7125`) for you, though the
   full `http://192.168.1.50:7125` works as well.

   **Continue** connects an address you typed but didn't test. If that fails you'll see why, and pressing **Continue** again skips the
   printer so you can add it later under **Printers**. Only enter an API key (the printer's access key) if yours asks for one, and
   keep it out of screenshots and bug reports.
8. Wait until it says **Connected** with **Demo data** off, then check that the temperatures and the print status match the printer. A
   connection that works doesn't prove every button does, so the [first connection](first-connection.md) guide starts with only
   watching.

You can add or change printers later under **Printers → Add a printer**, and adding one never starts a print. If you'd rather explore
first, press **Try the demo**. Its numbers are labelled as simulated, and its buttons can't reach a real U1.

## On my phone at home

1. Leave Deja Vu1 running with the computer awake, and have the phone, the computer and the printer on the same home network. Guest
   Wi-Fi often keeps devices apart, so avoid that.
2. On the computer, press **Connect your phone** on the Overview (it's also in Settings › Phone & away, and in setup). A QR code comes
   up. Point the phone's **Camera** at it and tap the link. Deja Vu1 opens on the phone and pairs itself, and the computer shows
   "connected and paired". Each code works once, for 10 minutes, and **New code** makes another one.
3. If you'd rather type it, open Safari (iPhone) or Chrome (Android) and type the address the sheet shows, for example
   `192.168.1.20:8000`. Use a **colon** before the port number. With a dot, `192.168.1.20.8000` isn't an address, so the phone searches
   the web and shows you pages about routers. If you still get search results, put `http://` in front.

   This is the computer's address and not the printer's. `localhost` won't work either, because on your phone that means the phone.
4. If the launcher can't find an address, look it up yourself. The menus differ a little between versions:

   - Windows: Settings → Network & internet → your connection → properties → IPv4 address
   - Mac: System Settings → Network → your connection → Details → TCP/IP
   - Linux: your desktop's network details, or run `hostname -I` and pick the address on your home network

   With a VPN on, you may see several.
5. Pick your real printer and leave **Demo data** off on the phone too. The phone uses the same printers, files and server settings,
   but your name, the printer you picked and the demo switch are remembered per browser.
6. To put it on the home screen, open **More → Install app** on the phone. It shows the steps for that phone, which are also below.

### Install it on your phone

**iPhone:** in Safari, use **Share → Add to Home Screen**, and turn on **Open as Web App** if it offers that.
[Apple's instructions](https://support.apple.com/guide/iphone/iphea86e5236/ios).

**Android:** Chrome only installs a website as an app from a secure address. That means `https://`, `localhost`, or an address you've
listed yourself in one of Chrome's settings. At home your phone opens Deja Vu1 at a plain address like `http://192.168.1.20:8000`, so
**Add to Home screen** only makes a shortcut that opens in a browser tab. You can fix that once per phone:

1. On the phone, open **More → Install app** in Deja Vu1. It shows the two things you need to copy.
2. Paste `chrome://flags/#unsafely-treat-insecure-origin-as-secure` into Chrome's address bar and open it.
3. Under **Insecure origins treated as secure**, paste the address exactly as the phone opens it (for example
   `http://192.168.1.20:8000`, with `http://` and the port) and set it to **Enabled**.
4. Tap **Relaunch**, go back to Deja Vu1 and press **Install Deja Vu1**, or use Chrome's menu ⋮ → **Add to Home screen** → **Install**.

This makes Chrome trust one address, which is your own computer on your own Wi-Fi. If that address changes, add the new one the same
way. You don't need the setting at all if you open Deja Vu1 through an `https://` address, such as Tailscale Serve or a Cloudflare
Tunnel ([remote access](remote-access.md)). The rule itself is in Chrome's source, in
`components/webapps/browser/installable/installable_evaluator.cc`.

Once it's installed it has its own window, and it shows a "dashboard is offline" page when it can't reach your computer. It doesn't
keep old printer readings or save up commands for later, so it can't control anything until it's connected again.
[What browsers need for this](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable).

Pairing is only there so you can see which devices you've used. It isn't a login: anyone on your network who can open Deja Vu1 can use
it, whether or not they're paired.

## On my phone away from home

1. Install [Tailscale](https://tailscale.com/download) (it's free) on the computer that runs Deja Vu1 and on your phone, and sign in to
   the same account on both.
2. On the computer, go to **Settings › Phone & away** and press **Turn on Away from home**.
3. Point the phone's camera at the code. Deja Vu1 opens at a private `https://…ts.net` address that works on any network as long as
   Tailscale is connected. **More → Install app** puts it on the home screen.

Tailscale is a separate app. Deja Vu1 runs its commands for you, and it never makes your dashboard public. The
[remote access guide](remote-access.md) has the details and another way, through Cloudflare Access. Please don't forward the port on
your router, because the app has no login.

## If the phone cannot open it

| What you see | What to do |
|---|---|
| Nothing opens, or it times out | Check that the computer is awake, that Deja Vu1 is running and that the address has `http://` and `:8000`. Try the address on the computer first, and make sure both are on the same home network. |
| It works on the computer but not on the phone | It's usually guest Wi-Fi or the computer's firewall, which is covered below. A VPN can also send the phone another way. |
| "Refused", or status 421 | The server doesn't know that host name. Use the computer's local IP address. If you have your own domain, see `DEJAVU_ALLOWED_HOSTS` in the remote guide. |
| Find printers finds nothing | Wake the printer and type its address. It can stay hidden if it's on another network, uses another port, or your router blocks the search. |
| Connection refused | Check the address and the port. Moonraker might not be running there. |
| API key / Unauthorized | Enter the printer's real key. Don't turn its sign-in off just to get rid of the message. |
| No readings | Check **Demo data**, which printer is selected, **Printer link** in Settings and the error it shows. When there's no connection the app shows nothing, because it won't make numbers up. |
| The phone stopped working after the router restarted | The computer probably got a new address. Use that one, or reserve an address for it in your router so it doesn't happen again. |

### Allow the app through the firewall

- **Windows:** set your home connection to Private. In Windows Security → Firewall & network protection → Allow an app through
  firewall, allow the Python program that runs Deja Vu1 on **Private** networks, and leave Public unticked. Keep the firewall on.
  [Microsoft's guide](https://support.microsoft.com/en-us/windows/security/firewall/risks-of-allowing-apps-through-windows-firewall).
- **Mac:** if the firewall is on, go to System Settings → Network → Firewall → Options and allow incoming connections for Python.
  "Block all incoming connections" can stop it from working. [Apple's guide](https://support.apple.com/en-ie/guide/mac-help/mh34041/mac).
- **Linux:** it depends on your firewall. On Ubuntu with UFW, allow TCP port 8000 **only from your own home network**. For
  `192.168.1.0/24` that's `sudo ufw allow proto tcp from 192.168.1.0/24 to any port 8000`, but use your own network's numbers.
  [Ubuntu's guide](https://ubuntu.com/server/docs/firewalls/).

Deja Vu1 also checks addresses itself and only answers local ones, but that doesn't replace a firewall.

## In its own window: the desktop app

If you'd rather not have it in a browser tab, open **Settings › Updates › Desktop app**.

**Install Deja Vu1** turns it into an app with its own window and an icon in the Start menu or Dock. It works in Chrome and Edge, on
the computer that runs Deja Vu1 (at `http://localhost:8000`). In Safari on macOS Sonoma or newer, use **File → Add to Dock**. Firefox
can't install websites as apps.

**In its own app window** makes the launcher open it in Edge or Chrome without tabs or an address bar, from the next start on.

If you close that window, Deja Vu1 keeps running for your phone.

## Updating

Every change becomes a new numbered release, so updates are small and come often. An update never touches your settings, printers or
files. It makes a safety copy first, and if the new version won't start, the old one comes back.

1. The easy way is **Settings › Updates › Check for updates**. If there's a newer version, press **Install update & restart**. Tick
   **Look for updates by itself** and it checks every hour, and the glass orb in the bottom right corner tells you. This works when
   Deja Vu1 was started with its launcher. You can do it during a print, because the printer runs its file by itself and Deja Vu1
   sends it nothing while it restarts.
2. If the button can't help, paste one block. (Version 0.8.0 has a bug in that button, so those copies need this once.) It stops the
   Deja Vu1 in Documents, puts the newest release over it and starts it again.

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

   You'll find the same blocks under **Settings › Updates › Update or repair with a command**.
3. With GitHub Desktop, press **Fetch origin**, then **Pull origin**, and start the launcher again. If it says you changed files, look
   at the list first. **Discard changes** is usually right, because your settings are in `backend/data/` and git never lists those. If
   you cloned the project before its history gets rewritten (the CHANGELOG will give the date), follow
   [these steps](#installed-with-git-or-github-desktop-before-the-history-rewrite) once instead.

The same card can also **Restart** the app, **Repair files** (it puts the app's own files back and leaves your data alone), make a
**Safety copy now** and **Stop** Deja Vu1.

Before your first update it's a good idea to make an **app-data backup** in Settings. It holds your settings, library files and printer
records, and you can restore it into a separate copy. It doesn't include the printer's firmware, slicing engines or their presets. See
[backup and recovery](backup-and-recovery.md).

### If Deja Vu1 won't open

If your browser says "Deja Vu1 isn't running right now", or the page stopped answering, paste one block. It starts the Deja Vu1 in
Documents if it isn't running. Then the window says **Deja Vu1 is ready and fully working**, or tells you what's wrong and what to
paste next. You can close the window after that.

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

If it still shows a problem, paste the update block from above. That one also repairs a copy by putting fresh app files in place, and
your settings, printers and files stay.

## Installed with git or GitHub Desktop before the history rewrite?

You can skip this if you installed from the zip or with the one-paste blocks.

Some planning folders moved to a private repository on 27 October 2026. The project's history on GitHub still has to be rewritten so
that old saved versions don't carry them either, and the CHANGELOG will give the date. Until then, git and GitHub Desktop copies
update as usual.

After the rewrite every saved version (a commit) has a new ID, so a copy from before it can't update the normal way. **Settings →
Version & updates** will say "This copy has its own commits", and GitHub Desktop will offer to pull and push at the same time. Please
don't do either, because it would bring the old history back into your copy.

You only have to do one of these once, and your settings, printers and files in `backend/data/` stay where they are.

**If git works in a terminal** (Mac, Linux, or Windows with Git installed), close Deja Vu1, open PowerShell or Terminal in your
`Deja_VU1` folder and run:

```text
git fetch origin
git reset --keep origin/main
```

The second command moves your copy onto the new history. It removes the moved folders, leaves `backend/data/` alone, and stops without
changing anything if it would overwrite a file you edited. Then start the launcher again.

**If you only have GitHub Desktop:**

1. Close Deja Vu1.
2. Copy the `data` folder from `backend/` in your `Deja_VU1` folder to somewhere safe, like your desktop.
3. In GitHub Desktop, choose **Repository → Remove** and tick the box that also moves the folder to the Recycle Bin (Trash on a Mac).
4. Choose **File → Clone repository**, pick `Jbyjre/Deja_VU1` and clone it to the same place.
5. Copy your saved `data` folder back into `backend/` in the new folder.
6. Start the launcher.

I tested the terminal steps on Linux against a rehearsal of the rewrite. Nobody has tried the GitHub Desktop steps on Windows or a Mac
yet.

## Questions

**Is it free?** Yes. It's MIT licensed, there's nothing to buy and you don't need an account.

**Do I need to install anything on the printer?** No. Deja Vu1 talks to Moonraker, which is already on every U1. The custom UI for the
printer's own screen is an extra that you can choose.

**Does it replace Snapmaker Orca?** It can, since it slices with Snapmaker Orca's own engine. If you like Orca, keep slicing there and
open the file in Deja Vu1, or use the plugin in [`orca-plugin/`](../orca-plugin/README.md).

**Does it work with other printers?** You can add any Klipper printer that has Moonraker the same way, but the plate, the 3D twin and
the checks are made for the U1.

**Can it break my printer?** It sends the same Klipper commands other programs do, and it checks them first: the heater limits, the
printer's size, and no moves before homing. Still, watch your first prints, like you would with any new tool. [Terms of use](terms.md)

**Who made it?** I'm one maker and I write it with an AI coding assistant. U1 owners help by testing it.

## What has been tested

It runs on my Snapmaker U1 with stock firmware 2.1.2, from a Windows computer, and that includes a two-colour print from start to end.
For every release the automated tests also run on Linux. They try the launcher, updates, going back to an old version and git copies
with real processes and real git repositories, and the Mac start-up with stand-ins. [testing.md](testing.md) has the dates.
