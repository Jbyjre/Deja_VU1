# How Deja Vu1 runs, and what it relies on

Deja Vu1 is a small program on your own computer. Your browser (or the installed app window) shows its pages, and the program does the work behind them. It talks to your U1, keeps your files and settings, and runs the slicing engine when you slice.

## What it needs from your computer

It needs **Python 3.8 or newer**, and only what comes with Python. If your computer has none, the install line and the double-click files download a copy that only Deja Vu1 uses, with no administrator password. On Windows that copy comes from python.org. On a Mac or Linux it's python.org's Python, packaged by the [python-build-standalone](https://github.com/astral-sh/python-build-standalone) project. Both are checked before they're used.

Any current **browser** shows the dashboard. For the app window you need Microsoft Edge or Google Chrome.

You only need the **slicing engine** if you slice inside Deja Vu1. If Snapmaker Orca or OrcaSlicer is already on your computer, Deja Vu1 finds and uses it. If not, the Slicer offers to download Snapmaker's own copy.

It's light: I built it for a computer with 8 GB of memory. On 24 November 2026 I measured it on a Linux cloud computer without a printer connected: the server used about 37 MB of memory and under 1% of one processor core, with or without a page open, and answered about a quarter of a second after it started (`tools/load-time.js` and a short memory check). Over a phone-like link (30 Mbit/s home Wi-Fi), the first visit downloads
about 1.2 MB and works after about 1.4 seconds. In a browser on the same computer that's about half a second. With a printer connected it does more, depending on what the printer reports, and I didn't measure that there.

## What runs, and when

| What | What it is | When it runs |
|---|---|---|
| The launcher | `start.py`, run by Python. Double-clicking `start-windows.bat`, `start-mac.command` or `start-linux.sh` runs it. | It starts the server, opens the dashboard and shows whether everything works. A small copy of it stays to restart the server after a crash and to install updates, and ends with the server. |
| The Mac app | **Deja Vu1** in Applications, a small program (`backend/mac/`) that starts the launcher and stays open beside it. macOS gives the permission to use your home network to this app. | On a Mac, as long as the server runs. Quitting it stops Deja Vu1. |
| The server | `backend/app.py`, run by Python. It answers the pages at http://localhost:8000. | While you use Deja Vu1, and until 5 minutes after its last page closes. |
| The slicing engine | Snapmaker Orca, either your own copy or the one Deja Vu1 downloaded into its own folder. | Only while it's slicing, at lower priority so the rest of the computer stays quick. |
| The pages | Your browser tab, or the installed app window. | While you have them open. Closing them doesn't harm a print. |

On Windows, the launcher and the server show up in Task Manager as **Python** or **pythonw.exe** (Python without a window). On a Mac you see **Deja Vu1** in the Dock, and **Python** next to it in Activity Monitor. There's no other program, service or background helper.

### What it does while it runs

- The printer sends its changes to Deja Vu1 over one connection, so Deja Vu1 doesn't have to keep asking.
- With a page open, it passes those changes on four times a second. If the printer stops answering, it also looks for it on your home network in case its address changed (every 10 minutes at most).
- With no page open, it looks at the printer's state every 2 seconds, which is enough to notice that a print ended or paused. It doesn't search the network then.
- It only checks for updates if you switched that on. That's one small request to GitHub an hour (every 15 minutes if you follow the newest files).
- It makes a safety copy of your settings when the newest one is 6 hours old. If you switched on Print watch with an AI, that looks at the camera during a print.

## When it stops

If you close the tab or the window, Deja Vu1 doesn't stop right away, because a print, a slice or a download may still be going. It stops 5 minutes after its last page closes, once:

- no Deja Vu1 page is open on any device (a phone counts too),
- no print is running or paused on a real printer,
- and nothing is being sliced, installed, updated or copied (such as a time-lapse).

Then the server and its launcher both end, and no Python is left running. Settings › Updates › Desktop app shows how long is left, or what's keeping it on.

During a print it stays on so it can record the time-lapse, the print and the filament it used. The print itself doesn't need Deja Vu1. The U1 runs its file on its own, so if you stop Deja Vu1 in the middle of a print, the print carries on.

**Settings › Updates › Stop Deja Vu1** stops it straight away.

## Starting it again

Open http://localhost:8000 or the installed app. If Deja Vu1 isn't running, you get a short page with a **Start Deja Vu1** button. Double-clicking the launcher works too.

## It doesn't start with the computer

Deja Vu1 doesn't start when you switch on or sign in to the computer, and there's no setting for it. Earlier versions could add an entry that did. The first time you start this version it removes that and tells you in the launcher window. If you'd rather do it by hand:

| System | What an earlier version may have added | How to remove it by hand |
|---|---|---|
| Windows | A Task Scheduler task named Deja Vu1, or `Deja Vu1.cmd` in the Startup folder. | Delete the task named Deja Vu1 in Task Scheduler, or the file in `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup`. |
| macOS | `~/Library/LaunchAgents/io.github.jbyjre.dejavu1.plist` | Delete that file and sign out. |
| Linux | `~/.config/autostart/deja-vu1.desktop` | Delete that file. |

## Where its files are

Everything stays in the folder you downloaded, mostly in `backend/data/`:

| Folder or file | What is in it |
|---|---|
| `backend/` | The server's program files. |
| `frontend/` | The pages, styles and pictures your browser shows. |
| `backend/data/` | Your printers, settings, plates, print record, spools, time-lapse frames and saved files. Back up this folder to keep your setup (see [backup-and-recovery.md](backup-and-recovery.md)). |
| `backend/data/engine/` | The slicing engine, once it's installed. |
| `backend/data/logs/` | `launcher.log` (starts, stops, updates) and `background.log` (what the server printed while it ran in the background). Look here if something went wrong. |

`DEJAVU_DATA_DIR` points `backend/data/` somewhere else for one start.

## What it connects to

| Where | Why | When |
|---|---|---|
| Your U1, on your home network (Moonraker, port 7125, and its camera) | Status, controls, files and video. | While a printer is set up. |
| GitHub | To check for and download Deja Vu1 updates, and to download the slicing engine. | When it checks for updates or you install the engine. |
| The AI service you chose | The assistant's answers. | Only once you've set up an AI and ask it something. |
| Services you set up yourself | Notifications (ntfy, Discord, Telegram), Home Assistant, WLED lights. | Only when you set them up. |

There's no Deja Vu1 account, and nothing is sent to me.
