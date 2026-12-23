# Security

[docs/security.md](docs/security.md) has the whole picture, with what was checked and what wasn't.

## Reporting a problem

Please don't open a public issue for a security problem. Use **Report a vulnerability** on the repository's **Security** tab on GitHub. If you don't see that option, open an issue that only asks for a private way to get in touch, without the details.

## What this dashboard is designed for

- **Your home network.** It controls printers, so it's meant to be reached from your own network. It only answers to addresses a public web site couldn't hand out: an IP address, `localhost`, a name with no dots, a home-network name such as `.local`, and any you list in `DEJAVU_ALLOWED_HOSTS`. That stops a web page from getting in by pointing its own domain at your dashboard (`host_is_local` in `backend/app.py`).
- **You choose who can use it.** Under Settings → Security → "Who can use Deja Vu1" you can pick any device on your network (the default), this computer and paired devices, or only this computer.
  - A device pairs once with a six-digit code and keeps its own key in an HttpOnly cookie. Deja Vu1 only stores a hash of that key, and unpairing makes it useless at once.
  - "Only this computer" turns paired devices away too, and closes the network port at the next start.
  - Requests through a tunnel's domain or a network address count as other devices, even from the same machine (`backend/pairing.py`, `_locked_out` in `backend/app.py`).
  - Only the computer itself can let every device in again, so a lost phone can't undo the lock.
  - Settings → Security also lists what other devices asked for lately and what was turned away.
- **Pages only run scripts from Deja Vu1's own files.** The server sends a Content-Security-Policy with the page, and the page has no inline handlers (`backend/security_headers.py`).
- **Away from home, through Tailscale or a protected tunnel.** Settings → Away from home shares the dashboard on your private Tailscale network (Tailscale Serve, never Funnel). A Cloudflare Tunnel needs Cloudflare Access in front of it ([docs/remote-access.md](docs/remote-access.md)). Never forward a router port to it.
- **Watch-only mode.** With Settings → Watch-only mode (or `DEJAVU_WATCH_ONLY=1`), the server refuses every command to a real printer. Readings, the camera and the emergency stop still work.
- **Secrets stay put.** API keys and notification tokens are never sent back to the browser in full. They're left out of config backups and hidden in the printer's Details log.
- **The server checks every printer command.** A print is checked again the moment it starts, temperatures and G-code have limits, and nobody can slip an emergency-stop line into a file edit.

Nothing is sent anywhere else unless you set it up. Notifications, WLED, Home Assistant, Spoolman and go2rtc are only contacted at addresses you enter.

## What is in scope

A report is in scope if it shows a way to:

- run a command, or read or change files, from a device, a web page or a file that the access choice or the checks above should have stopped;
- make the dashboard run a script that isn't one of its own files;
- read a saved token, a paired device's key or a file outside the data folder;
- use up the computer's memory or disk with a request that should have been refused;
- install an update that didn't come from the project's GitHub releases.

These are out of scope: a device you let in can do what you can do, traffic on your own network is plain `http`, and a person with access to your computer's files can read them. You'll find them under "What it does not protect against" in [docs/security.md](docs/security.md).

A fix goes out as a normal release, and the [changelog](CHANGELOG.md) says what it fixed. There is no bug bounty.
