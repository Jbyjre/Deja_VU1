# What leaves this computer

Deja Vu1 sends no usage counts, no analytics and no crash reports, and it needs no account. This list has everything that can leave your computer, and each of them starts with something you did.

This page is made from `frontend/privacy.json`, the list the Settings card shows. `tests/test_privacy.py` fails when the code can reach an address that is not on it.

Deja Vu1 never sends:

- Usage counts or analytics
- Crash reports
- An account or a sign-in to Deja Vu1
- Anything about you to the people who make Deja Vu1

## Connections to the internet

### Checking for a new version

- Where: api.github.com, github.com, raw.githubusercontent.com, release-assets.githubusercontent.com
- When: When you press Check for updates, or on a schedule if you turn on automatic checks in Settings. Automatic checks are off until you turn them on.
- What is sent: A request for GitHub's public list of releases or files, from a program named DejaVu1-updater. It says nothing about you or your printer. GitHub sees the request like any website does, including your network address. A downloaded file must match GitHub's own record of it before anything is installed.
- How to stop it: Leave automatic checks off and don't press Check for updates.
- Code: `backend/app_updates.py`

### Installing with the pasted line

- Where: deja-vu1.pages.dev, github.com, githubusercontent.com, www.python.org, releases.astral.sh
- When: When you paste the install line, or start Deja Vu1 on a computer without Python.
- What is sent: A request for the install script, the newest release and, if the computer has no Python, a copy of Python from python.org (Windows) or GitHub (Mac and Linux). These sites see the request like any website does, including your network address. The release and Python are checked against their published checksums before they are used.
- How to stop it: Download the zip from GitHub yourself, on a computer that has Python 3.8 or newer.
- Code: `backend/paste_blocks.py`

### Installing the slicing engine

- Where: api.github.com, github.com, githubusercontent.com
- When: When you press Install or Update on the Slicer's Engine card.
- What is sent: A request for Snapmaker's published release of Snapmaker Orca and then the download. GitHub sees the request like any website does, including your network address. The file is checked against its published checksum before it is used.
- How to stop it: Don't press Install or Update, or point Deja Vu1 at a copy you already have.
- Code: `backend/engine_installer.py`

### Reading an error code's guide

- Where: wiki.snapmaker.com, www.youtube-nocookie.com
- When: When you open the guide for an error code. A guide's video loads only after you press its play button.
- What is sent: A request for that guide page on Snapmaker's wiki, kept on this computer for 14 days. The wiki sees the request like any website does. When you press play, your browser contacts YouTube, which sees the address of the page it is shown on.
- How to stop it: Don't open a guide. The error table and its words are on this computer and work without one.
- Code: `backend/error_guides.py`, `backend/wiki_page.py`

### The AI you connect

- Where: the service you choose in AI, Connect: a plan you sign in to (OpenAI or Anthropic), one of the key services listed there, or a model on your own computer
- When: Only after you connect one, and only when you ask it something or turn on Print watch. With none connected nothing is sent.
- What is sent: Your message and the readings it needs to answer. Print watch and a photo you attach also send camera pictures. Your key goes only to that service, over https, and is never shown in full or kept in a backup.
- How to stop it: Disconnect the AI in AI, Connect.
- Code: `backend/ai_providers.py`, `backend/ai_signin.py`

### Alerts to your phone

- Where: ntfy.sh, discord.com, api.telegram.org
- When: Only if you add an ntfy topic, a Discord webhook or a Telegram bot in Settings, and only when one of your rules sends an alert.
- What is sent: The alert's text. A Print watch alert can carry the camera picture the AI judged. The service you chose sees it, like any message you send through it.
- How to stop it: Remove the topic, webhook or bot from Settings.
- Code: `backend/outbound.py`, `backend/notifications.py`

### A model link you paste

- Where: the public site in the link you paste
- When: Only when you paste a link to a model file in Models.
- What is sent: A plain request for that file. Only https links to public sites work; this computer and your home network are refused, even after a redirect.
- How to stop it: Don't paste a link.
- Code: `backend/model_inbox.py`

### Away from home

- Where: Tailscale, a program you install yourself
- When: Only when you press Share in Settings, Away from home.
- What is sent: Deja Vu1 runs Tailscale's own program on this computer and nothing else. Your devices then talk through Tailscale's connection, signed in to your own account.
- How to stop it: Press Stop sharing.

### Links you click

- Where: github.com, www.youtube.com, www.thingiverse.com, www.printables.com, thangs.com, makerworld.com, cults3d.com, www.myminifactory.com, www.yeggi.com, grabcad.com, duckduckgo.com, www.snapmaker.com, forum.snapmaker.com, space.snapmaker.com, account.snapmaker.com, snapmaker.formcrafts.com, tailscale.com
- When: When you click a link to a model site, a Snapmaker page, GitHub or Tailscale, or search for a model in Models.
- What is sent: Nothing from Deja Vu1: the link opens in your browser's own tab and your browser talks to that site. A search from Models sends that site the words you searched for. When you starred more than one site, or one that is not Printables, the search goes to DuckDuckGo instead.
- How to stop it: Don't click a link.

### Videos on the printer screen

- Where: www.youtube.com, googlevideo.com
- When: Only with Videos on the printer screen turned on (it starts off), when someone presses Play here on the printer's screen. Only the videos Snapmaker's error table links can be asked for.
- What is sent: yt-dlp on this computer asks YouTube for that one video, as a browser would, and FFmpeg downloads its pictures and captions. YouTube sees this computer's internet address. The pictures then go to the printer over your own network, with a key that changes at each start. Watching YouTube videos this way may go against YouTube's terms of service, so you decide if you want to turn it on.
- How to stop it: Leave Videos on the printer screen off in Settings, Advanced, Optional extras, or press Close on the printer's screen. The QR code still opens the video on a phone.
- Code: `backend/screen_video.py`

### Internet radio

- Where: all.api.radio-browser.info, de1.api.radio-browser.info, fi1.api.radio-browser.info, the station you play
- When: Only when you press Search in Settings, Alerts, Radio, or play a station.
- What is sent: The search sends your words to Radio Browser, a public list of stations run by volunteers. Playing a station connects your browser to that station, which sees your internet address like any website. Nothing about your printers or prints is sent.
- How to stop it: Leave Search and Play alone. Press Stop to end a station at once.
- Code: `backend/radio.py`


## Connections on your own network

### Your printer and its camera

- Where: the address you entered for each printer or camera
- When: While Deja Vu1 is open and a printer is connected.
- What is sent: Reads of the printer's state, and the commands you press. The camera picture is fetched from the printer's own address.
- How to stop it: Remove the printer, or turn on Watch-only mode to stop commands.
- Code: `backend/moonraker_transport.py`, `backend/camera.py`, `backend/stock_camera.py`, `backend/webrtc_camera.py`, `backend/webrtc_relay.py`

### Home Assistant, WLED and Spoolman

- Where: the address you entered for each one
- When: Only if you set one up in Settings.
- What is sent: The readings or light commands you chose, to an address on your own network.
- How to stop it: Remove the address in Settings.
- Code: `backend/wled_bridge.py`

### Putting Deja Vu1 on the printer's own screen

- Where: your printer, at the address you added
- When: While the Printer screen place is open it tests whether the printer answers (Moonraker's port and the root access port). Files and commands go to the printer only when you press Put it on my printer, Only check the printer, Keep it or Back to Snapmaker’s screen.
- What is sent: Short connection tests, then the printer screen's files and the install commands over SSH, signed in with the root password you type. The password goes only to the printer and is never saved. The printer's key is kept in a file of its own in Deja Vu1's data folder.
- How to stop it: Leave the Printer screen place closed and don't press its buttons. The printer's kept key is removed when you press Trust the printer’s new key, or with the data folder.
- Code: `backend/screen_setup.py`

### Finding a printer on your network

- Where: addresses on your own network
- When: When you press Find printers, test an address, or a saved printer stops answering at its address while a page is open.
- What is sent: A local announcement lookup and short connection tests to addresses on your own network, looking for a Moonraker printer.
- How to stop it: Add the printer by its address and don't press Find printers.
- Code: `backend/discovery.py`

### Sending a file to your phone

- Where: a phone on your own network
- When: Only when you press Send to phone on a library file or a kept time-lapse, and only for ten minutes or until you press Stop sharing.
- What is sent: That one file, to any device on your network that opens the link or scans its QR code. Nothing else on this computer opens. Deja Vu1 doesn't contact the phone: the phone asks for the file.
- How to stop it: Press Stop sharing, or wait ten minutes. Restarting Deja Vu1 also ends every link.
- Code: `backend/share_links.py`

### The terminal version and your own AI app

- Where: Deja Vu1 itself, on this same computer
- When: Only while you run Deja Vu1 in a terminal, or while an AI app you set up yourself asks about your printers. The AI app part is off until you switch it on in Settings, Advanced.
- What is sent: Your question, from one program on this computer to another. Nothing leaves the computer that way. What your AI app reads (printer state, file names, print checks) then goes wherever that app sends its chats, under its own privacy terms.
- How to stop it: Close the terminal, or choose Off on the AI card in Settings, Advanced.
- Code: `backend/terminal.py`

List last updated 2026-12-24.
