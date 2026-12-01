# Security

The whole picture, with what was checked and what was not, is in [docs/security.md](docs/security.md).

## Reporting a problem

Please don't open a public issue for a security problem. Use **Report a
vulnerability** on the repository's **Security** tab on GitHub. If that
option isn't shown, open an issue asking for a private way to get in touch,
without the details.

## What this dashboard is designed for

- **Your home network.** It controls printers, so it's meant to be reached
  from your own network. It answers only to addresses a public web site
  couldn't hand out: an IP address, `localhost`, a name with no dots, or a
  home-network name such as `.local`, plus any you list in
  `DEJAVU_ALLOWED_HOSTS`. That stops a web page from reaching it by
  pointing its own domain at your dashboard (`host_is_local` in
  `backend/app.py`).
- **A choice of who can use it.** Settings → Security → "Who can use Deja Vu1":
  any device on your network (the default), this computer and paired devices,
  or only this computer. A device pairs once with a six-digit code and holds
  its own key in an HttpOnly cookie; only a hash of the key is stored, and
  unpairing withdraws it at once. "Only this computer" also turns paired devices
  away and closes the network port at the next start. Requests through a
  tunnel's domain or a network address count as other devices, even from the
  same machine (`backend/pairing.py`, `_locked_out` in `backend/app.py`). Only
  the computer itself can let every device in again, so a lost phone cannot
  undo the lock. Settings → Security also lists what other devices asked for
  lately and what was turned away.
- **Pages run scripts only from Deja Vu1's own files.** The server sends a
  Content-Security-Policy with the page, and the page has no inline handlers
  (`backend/security_headers.py`).
- **Away from home through Tailscale or a protected tunnel.** Settings →
  Away from home shares the dashboard on your private Tailscale network
  (Tailscale Serve, never Funnel). A Cloudflare Tunnel needs Cloudflare Access
  in front of it ([docs/remote-access.md](docs/remote-access.md)). Don't
  forward a router port to it.
- **Watch-only mode.** Settings → Watch-only mode (or `DEJAVU_WATCH_ONLY=1`)
  makes the server refuse every command to a real printer; reads, the camera
  and the emergency stop still go through.
- **Secrets stay put.** API keys and notification tokens aren't sent back to
  the browser in full, are left out of config backups, and are masked in
  the printer's Details log.
- **Every printer command passes through the server's checks.** Start
  print is re-checked at the moment of starting, temperatures and G-code are
  bounded, and an emergency-stop line can't be slipped into a file edit.

Nothing is sent anywhere else unless you set it up: notifications, WLED,
Home Assistant, Spoolman and go2rtc are only contacted at addresses you
enter.

## What is in scope

A report is in scope when it shows a way to:

- run a command, or read or change files, from a device, a web page or a file that the access choice or the checks
  above should have stopped;
- make the dashboard run a script that is not one of its own files;
- read a saved token, a paired device's key or a file outside the data folder;
- use up the computer's memory or disk with a request that should have been refused;
- install an update that did not come from the project's GitHub releases.

It is out of scope that a device you let in can do what you can do, that traffic on your own network is plain
`http`, and that a person with access to your computer's files can read them. Those are listed under "What it does
not protect against" in [docs/security.md](docs/security.md).

A fix goes out as a normal release, and the [changelog](CHANGELOG.md) says what it fixed. There is no bug bounty.
