"""The web server: serves the page in ../frontend, answers its JSON API and pushes
live updates over a WebSocket (/api/live).

Standard library only. Run it with `python3 backend/app.py` and open
http://localhost:8000. Every request may carry ?printer=<id>; without it the
default printer is used. docs/api.md lists the addresses.

A route that reads printer data answers {"connected": false, "demo": false}
when no printer is connected, unless the request asks for simulated data with
?demo=1.
"""

import os as _os
import sys as _sys

if __name__ == "__main__" and _os.environ.get("DEJAVU_START_ERROR"):
    # The launcher tests a freshly installed version by starting it. If the
    # start fails, the last line of the error goes where the launcher reads it.
    def _note_start_error(kind, value, tb, _first=_sys.excepthook):
        try:
            import traceback
            last = "".join(traceback.format_exception_only(kind, value)).strip().splitlines()[-1:]
            with open(_os.environ["DEJAVU_START_ERROR"], "w", encoding="utf-8") as note:
                note.write((last[0] if last else kind.__name__)[:400])
        except Exception:
            pass
        _first(kind, value, tb)
    _sys.excepthook = _note_start_error

import errno
import gzip
import ipaddress
import http.cookies
import json
import os
import re
import socket
import sys
import threading
import time
import traceback
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

# Find the other backend modules from whatever folder the server was started
# in.
_BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _BACKEND_DIR)

import app_updates
import autostart
import automations
import backup
import logbook
import camera
import color_check
import comparison
import colour_map
import console
import storage
import cost_calculator
import discovery
import refind
import file_library
import filament_inventory
import spoolman_bridge
import fleet
import handoff
import idle_stop
import static_files
import attention
import on_printer
import your_changes
import webrtc_camera
import home_assistant_bridge
import led_status
import live_feed
import maintenance
import mock_moonraker
import modules
import notifications
import pairing
import access_log
import rate_limit
import screen_video
import security_headers
import photo_studio
import insights
import memory
import orca_import
import readiness
import selfcheck
import print_queue
import qr
import printer_control
import sandbox
import sanity_check
import slicer_bridge
import timelapse
import tool_setup
import updates
import update_hold
import remote
import ai_assistant
import ai_providers
import tester
import tester_report
import watch_only
import websocket
import wled_bridge
from app_shared import (
    DejaVuServer, DualStackServer, LIVE_FPS, LIVE_SECONDS, LISTENING, MAX_CONNECTIONS, MAX_UPLOAD,
    PORT, PORT_IN_USE, _APP_ROUTES, _CONTROL_ACTIONS, _DATA_ROUTES, _FARM_ROUTES, _Gone,
    _LOCAL_SUFFIXES, _QUEUE_ACTIONS, _close_down, _host_name, _print_phone_qr, _q, _restart_soon,
    module_routes)
import app_post
from app_get import GetRoutes  # GET routes, the WebSocket and the timed dispatch
from app_post import PostRoutes

# The dashboard's HTML/CSS/JS lives here.
_FRONTEND_DIR = os.path.join(os.path.dirname(_BACKEND_DIR), "frontend")


# Extra names this dashboard answers to (see _host_allowed), such as your own
# domain: DEJAVU_ALLOWED_HOSTS=printer.example.com
EXTRA_HOSTS = {h.strip().lower() for h in os.environ.get("DEJAVU_ALLOWED_HOSTS", "").split(",")
               if h.strip()}


def host_is_local(host):
    """Is this Host header a name only the home network could have given?

    An IP address, a name without dots ("raspberrypi"), localhost, or a suffix
    such as .local. A public site can't use any of those, which blocks DNS
    rebinding: a web page pointing its own domain at this address to get around
    the browser's same-site rules.
    """
    name = _host_name(host)
    if not name:
        return False
    if name in EXTRA_HOSTS:
        return True
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        pass
    return name == "localhost" or "." not in name or name.endswith(_LOCAL_SUFFIXES)


def phone_link(base=None):
    """The address, a one-time pairing code and a QR code of both, for opening the
    dashboard on a phone.

    `base` is the address the asking page was opened at. It is used as it is
    unless it is localhost, which a phone can't reach; then the computer's
    home-network address goes in.
    """
    origin = None
    try:
        parts = urlparse(str(base or "").strip())
        if (parts.scheme in ("http", "https") and parts.hostname and "@" not in parts.netloc
                and parts.hostname not in ("localhost", "127.0.0.1", "::1")
                and host_is_local(parts.netloc)):
            origin = f"{parts.scheme}://{parts.netloc}"
    except ValueError:
        origin = None
    addresses = discovery.home_addresses()
    if origin is None and addresses:
        origin = f"http://{addresses[0]}:{PORT}"
    shown = _host_name(urlparse(origin).netloc) if origin else None
    code = pairing.generate_code()
    out = {"origin": origin, "port": PORT, "code": code["code"], "expires_at": code["expires_at"],
           "others": [f"http://{a}:{PORT}" for a in addresses if a != shown]}
    if origin:
        out["url"] = f"{origin}/?pair={code['code']}"
        out["qr"] = qr.rows(out["url"])
    return out


class DejaVuHandler(PostRoutes, GetRoutes, SimpleHTTPRequestHandler):
    """Handles every request: /api/ here, everything else as a file from the
    frontend folder."""

    # A client that connects and sends nothing would hold a thread forever.
    # Live connections raise this once they are set up (_handle_websocket).
    timeout = 60
    # Not every Python install has these in its mime table.
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      ".webmanifest": "application/manifest+json", ".svg": "image/svg+xml",
                      ".js": "text/javascript", ".css": "text/css", ".mp4": "video/mp4"}

    def __init__(self, *args, **kwargs):
        # Tell the built-in file server to serve out of the frontend folder.
        super().__init__(*args, directory=_FRONTEND_DIR, **kwargs)

    # Keep the connection open, so the page's hundred files don't each need a
    # new one. Only a reply to a GET with a known length does; everything else
    # sends "Connection: close" (end_headers).
    protocol_version = "HTTP/1.1"
    # Headers and body leave as separate small writes, and Nagle's algorithm
    # holds the second back about 40 ms per file on a kept-open connection.
    # Opening the dashboard on this computer went from about 880 ms to 500 ms
    # (24 November 2026).
    disable_nagle_algorithm = True

    def send_response(self, code, message=None):
        self._reply = {"status": code, "length": False, "connection": False, "keep": True}
        self._content_type = ""
        self._csp_sent = False
        super().send_response(code, message)

    def _no_keep_alive(self):
        """This reply ends when the connection closes (a stream that may stop short)."""
        getattr(self, "_reply", {})["keep"] = False

    def end_headers(self):
        reply = getattr(self, "_reply", None)
        if reply is not None and self.request_version != "HTTP/0.9":
            keep = (self.command in ("GET", "HEAD") and reply["keep"]
                    and (reply["length"] or reply["status"] in (204, 304)))
            if not keep:
                if not reply["connection"]:
                    self.send_header("Connection", "close")
                self.close_connection = True
        # Sent with every response:
        # - nosniff: a stored file is only treated as the type we say.
        # - frame-ancestors / X-Frame-Options: no other site can load the
        #   dashboard in an invisible frame and steal clicks.
        # - Referrer-Policy: addresses don't leak to other sites.
        # - Content-Security-Policy: scripts run only from the app's own files
        #   (security_headers.py).
        # - Permissions-Policy: browser features the app doesn't use are off.
        for name, value in security_headers.OTHER_HEADERS.items():
            self.send_header(name, value)
        self.send_header("Permissions-Policy", security_headers.PERMISSIONS_POLICY)
        if self._is_page() and not getattr(self, "_csp_sent", False):
            self.send_header("Content-Security-Policy", self._page_policy())
        else:
            self.send_header("Content-Security-Policy", "frame-ancestors 'self'")
        self._csp_sent = False
        # Without a caching rule a browser guesses one, and could run last
        # week's scripts against today's page after an update. no-cache means
        # "check first"; an unchanged file costs a 304. API answers set their
        # own rule.
        if not self.path.startswith("/api/") and not getattr(self, "_cache_rule_sent", False):
            self.send_header("Cache-Control", "no-cache")
        self._cache_rule_sent = False
        super().end_headers()

    def _is_page(self):
        """One of the app's own HTML pages (not an API answer, which sets its own rules)."""
        return (getattr(self, "_content_type", "").startswith("text/html")
                and not (self.path or "").startswith("/api/"))

    def _page_policy(self):
        path = ""
        try:
            path = self.translate_path(self.path)
            if os.path.isdir(path):
                path = os.path.join(path, "index.html")
        except Exception:
            path = ""
        return security_headers.page_policy(self.headers.get("Host"),
                                            security_headers.inline_hashes(path))

    def send_header(self, keyword, value):
        name = keyword.lower()
        if name == "content-type":
            self._content_type = str(value)
        if name == "content-security-policy":
            self._csp_sent = True
        if name == "cache-control":
            self._cache_rule_sent = True
        reply = getattr(self, "_reply", None)
        if reply is not None and name == "content-length":
            reply["length"] = True
        if reply is not None and name == "connection":
            reply["connection"] = True
        super().send_header(keyword, value)

    # helpers

    def _send_json(self, payload, status=200, cookie=None, headers=None):
        """Send a Python dictionary back to the browser as JSON."""
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        gzipped = len(body) > 32 * 1024 and "gzip" in (self.headers.get("Accept-Encoding") or "")
        if gzipped:
            # Large replies (a print's preview, the file list) load several
            # times faster compressed.
            body = gzip.compress(body, 5)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if gzipped:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        # Stop the browser caching API responses, so the dashboard always
        # shows current data when it refreshes.
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, data, content_type, filename=None, cache=False, csp=None):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Cache-Control", "private, max-age=60" if cache else "no-store")
        if csp:
            # a page that brings its own rule (a plugin's pane)
            self.send_header("Content-Security-Policy", csp)
        elif content_type.startswith("text/html"):
            # The tester report is one page with no scripts: nothing may run or
            # load in it.
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'self'")
        if content_type.startswith("image/svg"):
            # An SVG must not run script.
            self.send_header("Content-Security-Policy", "script-src 'none'")
        self.end_headers()
        self.wfile.write(data)

    def _send_stream(self, status, content_type, chunks, length=None, extra=None, filename=None):
        """Send a body as it arrives (a video from the printer), so it starts
        playing at once and isn't held in memory. A printer that stops part-way
        leaves a short body, which the browser treats as a failed video."""
        self.send_response(status)
        # a printer that stops part-way leaves the body short: only a close ends it
        self._no_keep_alive()
        self.send_header("Content-Type", content_type)
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            for chunk in chunks:
                self.wfile.write(chunk)
        except Exception:  # the headers are out: all that is left is to end the connection
            self.close_connection = True

    def _send_file_ranged(self, path, content_type, filename=None):
        """A file from disk, in pieces, answering a single 'Range: bytes=a-b' so a
        video can be scrubbed."""
        size = os.path.getsize(path)
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "").strip())
        start, end, status = 0, size - 1, 200
        if match and (match.group(1) or match.group(2)):
            first, last = match.groups()
            start, end = ((max(0, size - int(last)), size - 1) if first == "" else
                          (int(first), min(size - 1,
                                           int(last) if last else size - 1)))
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return None
            status = 206

        def pieces():
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(65536, left))
                    if not chunk:
                        return
                    yield chunk
                    left -= len(chunk)

        extra = {"Content-Range": f"bytes {start}-{end}/{size}"} if status == 206 else None
        return self._send_stream(
            status, content_type, pieces(), length=end - start + 1, extra=extra, filename=filename
        )

    def _content_length(self):
        """The body size the browser declared. A negative one is refused: the read
        would wait for the connection to close and tie up a thread."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("The request's Content-Length isn't a number")
        if length < 0:
            raise ValueError("The request's Content-Length can't be negative")
        return length

    def _read_json_body(self):
        """Read and parse the JSON a browser sent us in a POST request."""
        length = self._content_length()
        if not length:
            return {}
        if length > 1024 * 1024:
            raise ValueError("Request is too large")
        raw = self.rfile.read(length)
        try:
            body = json.loads(raw)
        except ValueError:
            raise ValueError("The request wasn't valid JSON")
        return body if isinstance(body, dict) else {}

    def _read_raw_body(self, max_bytes=MAX_UPLOAD):
        length = self._content_length()
        if not length:
            raise ValueError("The file is empty")
        if length > max_bytes:
            raise ValueError(f"Files over {max_bytes//(1024*1024)} MB can't be added")
        data, remaining = [], length
        while remaining:
            chunk = self.rfile.read(min(remaining, 1 << 20))
            if not chunk:
                # The browser went away part-way, so this is half a file. An
                # existing copy with the same name stays.
                raise _Gone()
            data.append(chunk)
            remaining -= len(chunk)
        return b"".join(data)

    def log_message(self, fmt, *args):
        """One line per action (POST) or refused request, so the launcher window
        stays readable."""
        # A garbled request line (https:// sent to this port, a port scanner)
        # is logged before self.path exists.
        path = getattr(self, "path", "").split("?")[0]
        if path.startswith("/s/"):
            # the key is the permission, so it is kept out of the window and
            # the log
            path = "/s/(a shared file's link)"
        command = getattr(self, "command", None) or "?"
        if fmt != '"%s" %s %s' or len(args) < 2:
            console.write(f"  {command} {path}: {fmt % args}\n")
            return
        status = str(args[1])
        quiet = ("/api/live/snapshot", "/api/live/events", "/api/app/ready",
                 "/api/colorcheck/readings", "/api/benchtest/reading")
        if status[:1] not in ("4", "5") and (command in ("GET", "HEAD") or path in quiet):
            return
        # console.write can't raise. A log line with sys.stderr missing once
        # broke every reply.
        console.write(f"  {command} {path}"
                      + (f" (answered {status})" if status[:1] in ("4", "5") else "") + "\n")

    def _module_blocked(self, module_id):
        if module_id and not modules.is_enabled(module_id):
            self._send_json({"error": "Module disabled", "module_disabled": True}, status=403)
            return True
        return False

    def _query(self):
        return parse_qs(urlparse(self.path).query)

    def _wants_demo(self):
        """Does the URL ask for simulated data with ?demo=1?"""
        wanted = self._query().get("demo", ["0"])[0] in ("1", "true", "yes")
        if wanted:
            live_feed.mark_demo_seen()
        return wanted

    def _printer_id(self):
        """The printer this request is about. An unknown name is an error, so a
        request can't answer for the wrong printer."""
        requested = self._query().get("printer", [""])[0]
        if not requested:
            return mock_moonraker.default_printer_id()
        if mock_moonraker.has_printer(requested):
            return requested
        if any(p["id"] == requested for p in fleet.registered()):
            return requested          # a real, registered printer - not connected yet
        raise LookupError(f"Unknown printer: {requested}")

    @staticmethod
    def _tag(payload, connected):
        """Mark simulated data as demo, so the dashboard can badge it."""
        payload["connected"] = connected
        payload["demo"] = not connected
        return payload

    # request handling

    def _host_allowed(self):
        """Refuse requests addressed to a name that isn't this dashboard's.

        Allowed: a local-looking name (host_is_local), anything in
        DEJAVU_ALLOWED_HOSTS, and no Host header at all (not a browser). A
        Cloudflare Tunnel keeps your domain in the Host header, so it goes in
        DEJAVU_ALLOWED_HOSTS (docs/remote-access.md). Don't add an exception
        for requests that look forwarded by cloudflared (a Cf-Connecting-Ip
        header): a web page on this computer can set that header itself.
        """
        host = self.headers.get("Host", "")
        if not host or host_is_local(host):
            return True
        self._note_refused(421, "wrong_name")
        self._send_json(
            {
                "error": f"Refused: this dashboard doesn't answer to \"{_host_name(host)}\". "
                "If that is your own address for it, start the server with "
                f"DEJAVU_ALLOWED_HOSTS={_host_name(host)}"
            },
            status=421)
        return False

    def _extra_hosts(self):
        """The names set in DEJAVU_ALLOWED_HOSTS (a tunnel's domain), for Settings > Security."""
        return sorted(EXTRA_HOSTS)

    # the device lock (pairing.py)

    _OPEN_WHEN_LOCKED = {"/api/pairing/status", "/api/pairing/redeem"}

    def _this_computer(self):
        """A browser on this computer, reached as localhost (not via a tunnel or
        network address)."""
        ip = (self.client_address or ("",))[0]
        try:
            address = ipaddress.ip_address(ip.split("%")[0])
            # On the dual-stack socket an IPv4 caller shows as ::ffff:a.b.c.d;
            # judge the IPv4 address itself.
            address = getattr(address, "ipv4_mapped", None) or address
            loopback = address.is_loopback
        except ValueError:
            loopback = False
        return (loopback and _host_name(self.headers.get("Host", "")).lower()
                in ("localhost", "127.0.0.1", "::1"))

    def _device(self):
        jar = http.cookies.SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except http.cookies.CookieError:
            return None
        morsel = jar.get(pairing.COOKIE)
        device = pairing.device_for(morsel.value) if morsel else None
        if device:
            pairing.touch(device["id"])
        return device

    def _peer(self):
        """The caller's address as text (an IPv4 caller on the dual-stack socket
        shows as ::ffff:a.b.c.d)."""
        ip = (self.client_address or ("",))[0]
        try:
            address = ipaddress.ip_address(ip.split("%")[0])
            return str(getattr(address, "ipv4_mapped", None) or address)
        except ValueError:
            return str(ip)[:64]

    def _note_refused(self, status, reason):
        """Record a refused request for Settings > Security (access_log.py)."""
        try:
            access_log.note("refused",
                            urlparse(self.path).path,
                            status,
                            self._peer(),
                            agent=pairing.browser_name(self.headers.get("User-Agent")),
                            reason=reason)
        except Exception:
            pass

    def _note_command(self):
        """Record a POST from another device and how it ended."""
        try:
            if self._this_computer():
                return
            device = self._device()
            access_log.note("command",
                            urlparse(self.path).path, (getattr(self, "_reply", None)
                                                       or {}).get("status", 0),
                            self._peer(),
                            device=device["name"] if device else None,
                            agent=pairing.browser_name(self.headers.get("User-Agent")))
        except Exception:
            pass

    def _locked_out(self):
        """Turn away a device pairing.mode doesn't let in: 401 for an unpaired
        one, 403 when only this computer may use it. This computer always gets
        in."""
        if not pairing.lock_enabled() or self._this_computer():
            return False
        route = urlparse(self.path).path
        if pairing.mode() != "this_computer":
            if route == screen_video.ROUTE and screen_video.key_ok(_q(self._query(), "key", "")):
                # the printer's own screen, with the key Deja Vu1 left in its database
                return False
            if route in self._OPEN_WHEN_LOCKED or self._device():
                return False
            self._note_refused(401, "not_paired")
            self._send_json(
                {
                    "error": "This dashboard only answers devices that have been paired with it. "
                             "Enter the pairing code shown on a paired device (Settings, Pair a "
                             "phone), or open it on the computer it runs on.",
                    "pairing_required": True,
                },
                status=401,
            )
            return True
        if route == "/api/pairing/status":
            return False
        self._note_refused(403, "this_computer_only")
        self._send_json(
            {
                "error": "Deja Vu1 is set to answer only the computer it runs on. Open it there, at "
                         f"http://localhost:{PORT}, or change this under Settings, Security.",
                "this_computer_only": True
            },
            status=403)
        return True

    def _too_fast(self):
        """Hold back a device that sends commands faster than rate_limit allows:
        429 with the seconds to wait."""
        ok, wait = rate_limit.check(self._peer(), urlparse(self.path).path)
        if ok:
            return False
        if not self._this_computer():
            self._note_refused(429, "too_fast")
        self._send_json(
            {
                "error": f"Too many commands too fast from this device. Wait {wait} seconds and try "
                         "again.",
                "rate_limited": True,
                "retry_after": wait,
            },
            status=429,
            headers={"Retry-After": str(wait)},
        )
        return True

    def _refuse_page(self):
        """With "only this computer" on, another device is not even handed the page."""
        route = self.path.split("?")[0]
        if route in ("/", "/index.html"):
            self._note_refused(403, "this_computer_only")
        body = (
            "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            "<title>Deja Vu1</title><body style='font:16px system-ui;margin:12vh "
            "auto;max-width:30em;padding:0 1em'><h1 style='font-size:1.2em'>This dashboard answers "
            "only the computer it runs on</h1><p>"
            "Open Deja Vu1 on that computer, or switch this under Settings, Security.</p>"
        ).encode("utf-8")
        self.send_response(403)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _note_page(self):
        """Any request but the launcher's own checks means a page is open
        (idle_stop.py). Not a security check."""
        # The launcher's checks and a colour sensor's readings don't count as
        # an open page, or a powered sensor would keep the app running.
        if not self.headers.get("User-Agent", "").startswith(("Python-urllib", "DejaVu1-sensor/")):
            idle_stop.page_seen()

    def do_GET(self):
        if not self._host_allowed():
            return None
        self._note_page()
        if self.path.startswith("/api/"):
            if self._locked_out():
                return None
        elif pairing.mode() == "this_computer" and not self._this_computer():
            return self._refuse_page()
        if self.path.startswith("/s/"):
            return self._send_share()
        if self.path.split("?")[0] == "/api/app/alive":
            # The launcher, every open page and the offline page ask this all
            # the time, so it does no disk scan and waits for nothing.
            return self._send_json({
                "alive": True, "version": app_updates.version(), "server_pid": os.getpid(),
                "launch_id": os.environ.get("DEJAVU_LAUNCH_ID", ""),
                "restarting": update_hold.active(), "your_changes": your_changes.stamp()
            })
        if self.path.startswith("/api/live") and websocket.is_upgrade_request(self.headers):
            idle_stop.socket_opened()
            try:
                return self._handle_websocket()
            finally:
                # the socket carried the live feed and can't be used again
                self.close_connection = True
                idle_stop.socket_closed()
        if self.path.startswith("/api/"):
            return self._dispatch(self._handle_api_get)
        # Not an API call, so serve a file from the frontend folder.
        if self.path.startswith("/media/") and self.headers.get("Range"):
            return self._send_media_range()
        if static_files.send(self):
            return None
        return super().do_GET()

    def _send_media_range(self):
        """Answer a single "Range: bytes=a-b" request for a video under /media/,
        so it can be scrubbed. Anything else gets the whole file."""
        path = self.translate_path(self.path)
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "").strip())
        if (not match or not os.path.isfile(path)
                or not path.startswith(os.path.join(_FRONTEND_DIR, "media"))):
            return super().do_GET()
        size = os.path.getsize(path)
        first, last = match.groups()
        if first == "":
            start, end = max(0, size - int(last or 0)), size - 1
        else:
            start, end = int(first), min(size - 1, int(last) if last else size - 1)
        if start > end or start >= size:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return None
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(65536, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)
        return None

    def do_HEAD(self):
        if not self._host_allowed():
            return None
        if pairing.mode() == "this_computer" and not self._this_computer():
            return self._refuse_page()
        return super().do_HEAD()

    def do_POST(self):
        if not self._host_allowed():
            return None
        if not self._same_origin():
            self._note_refused(403, "other_site")
            return self._send_json({"error": "Refused: this request came from another website"},
                                   status=403)
        if self._locked_out():
            return None
        if self._too_fast():
            return None
        self._note_page()
        try:
            return self._dispatch(self._handle_api_post)
        finally:
            self._note_command()

    def _same_origin(self):
        """Is this POST or WebSocket from one of our own pages? There is no login,
        so without this any web page could send "cancel print". Requests
        without an Origin (curl, scripts, the tests) don't come from a page and
        are allowed."""
        # Browsers also send Sec-Fetch-Site, which a page can't change.
        # "cross-site" is another website whatever Origin says. Scripts and
        # sensors send none.
        if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            return False
        origin = self.headers.get("Origin")
        if not origin:
            return True
        # With its httpHostHeader option set, cloudflared moves the original
        # Host to X-Forwarded-Host.
        allowed = {h.strip().lower() for h in (self.headers.get("Host", ""),
                   self.headers.get("X-Forwarded-Host", "")) if h}
        return urlparse(origin).netloc.lower() in allowed

    def _dispatch(self, handler):
        started = time.perf_counter()
        try:
            return self._dispatch_timed(handler)
        finally:
            tester.note_handler(self.command, self.path, (time.perf_counter() - started) * 1000.0)


    def _note_refusal(self, status, words):
        """Tester mode: a command (a POST) the printer or a safety check turned
        down. A failed read is only a failed request."""
        if self.command == "POST":
            tester.note_refused(self.path, status, words)

    def _gate(self, connected):
        """True when printer figures may be served (and sent the refusal if not)."""
        if not connected and not self._wants_demo():
            self._send_json({"connected": False, "demo": False})
            return False
        return True


    def _demo_allowed(self, connected):
        if connected or not self._wants_demo():
            self._send_json({"error": "Only available with demo data switched on, and "
                                      "never while a real printer is connected"}, status=403)
            return False
        return True


    def _handle_maintenance(self, connected, force_disconnected, action, require=None):
        if self._module_blocked("maintenance"):
            return None
        # The maintenance log only changes for a real printer or in a demo,
        # like the read endpoints.
        if force_disconnected or (not connected and not self._wants_demo()):
            return self._send_json({"connected": False, "demo": False}, status=409)

        body = self._read_json_body()
        if require and not body.get(require):
            return self._send_json({"error": f"Missing {require}"}, status=400)
        return self._send_json(self._tag(action(body), connected))

    # the camera relay

    def _screen_video_stream(self, query):
        """A video as small pictures for the printer's own screen
        (screen_video.py). The printer sends the key from the offer in its
        database; any other caller gets a 403."""
        if not screen_video.key_ok(_q(query, "key", "")):
            self._note_refused(403, "video_key")
            return self._send_json(
                {"error": "This address plays videos only for the printer that was given its key."},
                status=403)
        try:
            start = float(_q(query, "t", "0") or 0)
        except ValueError:
            start = 0.0
        try:
            head, args = screen_video.plan(_q(query, "v", ""), start,
                                           screen_video.clamp_fps(_q(query, "fps", "")))
        except screen_video.VideoProblem as exc:
            screen_video.asked_for(_q(query, "v", "")[:20], str(exc))
            return self._send_json({"error": str(exc)}, status=409)
        screen_video.asked_for(head["id"])
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.close_connection = True

        def write(data):
            self.wfile.write(data)
            self.wfile.flush()
        screen_video.stream(write, head, args)
        return None

    def _camera_live(self):
        """The printer's built-in camera as one MJPEG stream, which an <img> shows
        without help. Asks for the next picture as soon as one arrives, at most
        LIVE_FPS a second, and sends only pictures that changed."""
        if not mock_moonraker.is_real(mock_moonraker.selected_printer_id()):
            return self._send_json(
                {"error": "Live pictures come from a real printer. The demo shows single pictures"},
                status=409)
        # a camera that can't start says why, before any picture
        frame, mime = mock_moonraker.camera_snapshot()
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=dvframe")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.close_connection = True
        last, ends = None, time.monotonic() + LIVE_SECONDS
        while time.monotonic() < ends:
            asked = time.monotonic()
            if frame != last:
                try:
                    self.wfile.write(b"--dvframe\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                     + str(len(frame)).encode() + b"\r\n\r\n" + frame + b"\r\n")
                    self.wfile.flush()
                except OSError:
                    return None              # the page closed or turned the camera off
                last = frame
            time.sleep(max(0.0, 1 / LIVE_FPS - (time.monotonic() - asked)))
            try:
                frame, _ = mock_moonraker.camera_snapshot()
            except (ValueError, OSError):
                # the page falls back to single pictures and shows the reason
                return None
        return None

    def _relay_camera(self):
        upstream = camera.open_stream()
        ctype = upstream.headers.get("Content-Type", "")
        if not camera.looks_like_camera(ctype):
            # Relay camera streams only, so this can't be used to read another
            # device's web page.
            upstream.close()
            return self._send_json({"error": "That address didn't answer like a camera stream "
                                             f"(it sent {ctype or 'no content type'})"}, status=502)
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.close_connection = True

        def write(chunk):
            try:
                self.wfile.write(chunk)
                self.wfile.flush()
            except OSError:
                raise _Gone()

        try:
            camera.relay(upstream, write, lambda: False)
        finally:
            upstream.close()

    # the live WebSocket


SLICE_GRACE = 90               # seconds a running slice may finish before an update restarts anyway


def _let_slices_finish(step):
    """Give a running slice SLICE_GRACE seconds before a restart, then stop it
    cleanly. Returns how many were stopped."""
    try:
        if not slicer_bridge.any_active():
            return 0
        step("slices")
        deadline = time.monotonic() + SLICE_GRACE
        while slicer_bridge.any_active() and time.monotonic() < deadline:
            time.sleep(0.5)
        stopped = slicer_bridge.cancel_all("Stopped for an update. Slice it again")
        deadline = time.monotonic() + 10
        while stopped and slicer_bridge.any_active() and time.monotonic() < deadline:
            time.sleep(0.25)
        return stopped
    except Exception:
        # 0.8.0 crashed here and its Install button never worked, so an error
        # in this check must not block the update.
        traceback.print_exc()
        return 0


def _install_update(server, repair=False, background=False):
    """Stage an update, then restart into it.

    Printers don't matter here: a print runs on the printer, so an update
    needn't wait for one. Refusals that can be known at once come back at once.
    With background=True (the Install and Repair buttons) the download runs on
    its own thread and app_updates.job() reports each step, so a reload finds
    it.
    """
    if os.environ.get("DEJAVU_LAUNCHER") != "1":
        raise ValueError(
            "This copy was started without the double-click launcher, so it can't restart into an "
            "update. Close its window and start Deja Vu1 with the launcher, or paste the update "
            "block"
        )
    if app_updates.job_running():
        raise ValueError("An update is already being installed. This page shows its progress")
    app_updates.set_job("working", "checking", repair=repair)
    if not background:
        return _run_install(server, repair, raise_errors=True)
    threading.Thread(target=_run_install, args=(server, repair), name="update-install",
                     daemon=True).start()
    return {"started": True, "job": app_updates.job()}


def _run_install(server, repair, raise_errors=False):
    def step(name, **extra):
        app_updates.set_job("working", name, repair=repair, **extra)
    try:
        step("safety")
        try:
            memory.snapshot("before-update")
        except Exception:
            # go on without a safety copy
            pass
        result = app_updates.prepare(repair=repair, step=step)
    except Exception as exc:
        words = app_updates._words(exc)
        print(f"  The update could not be installed: {words}", flush=True)
        if not isinstance(exc, ValueError):
            traceback.print_exc()
        app_updates.set_job("failed", "failed", words, repair=repair)
        tester.record("update",
                      **{"from": app_updates.version(), "to": None, "ok": False, "words": words})
        if raise_errors:
            raise
        return None
    stopped = _let_slices_finish(step)
    app_updates.set_job("restarting", "restarting", repair=repair, version=result.get("version"),
                        slices_stopped=stopped)
    print(f"  Update {result.get('version', '')} is ready. Restarting into it now.", flush=True)
    # A moment longer than before, so the page that pressed Install hears
    # "restarting" first.
    _restart_soon(server, wait=1.5, reason="update")
    return result


def _listen():
    """IPv6 and IPv4 on one socket where the system allows it (DualStackServer),
    else IPv4. With "only this computer" chosen (pairing.mode) the port opens
    on localhost from the next start."""
    if pairing.mode() == "this_computer":
        server = DejaVuServer(("127.0.0.1", PORT), DejaVuHandler)
        LISTENING["loopback_only"] = True
        return server
    LISTENING["loopback_only"] = False
    if socket.has_ipv6 and os.environ.get("DEJAVU_IPV4_ONLY") != "1":
        try:
            return DualStackServer(("::", PORT), DejaVuHandler)
        except OSError as exc:
            if exc.errno in (errno.EADDRINUSE, 10048) or getattr(exc, "winerror", None) == 10048:
                raise
    return DejaVuServer(
        ("0.0.0.0", PORT), DejaVuHandler
    # nosec B104: the dashboard is meant to be reachable on the home network;
    # Settings, Security can limit it
    )


def _bind(attempts=10, wait=0.5):
    """The server on PORT. A port held by a copy that is closing frees up within
    seconds, so ask again; one another program keeps is reported with what to
    do."""
    for attempt in range(attempts):
        try:
            return _listen()
        except OSError as exc:
            in_use = (exc.errno in (errno.EADDRINUSE, 10048)
                      or getattr(exc, "winerror", None) == 10048)
            if not in_use:
                raise
            if attempt + 1 < attempts:
                time.sleep(wait)
    print("=" * 58)
    print(f"  Deja Vu1 couldn't start: port {PORT} is already in use by another program.")
    print("  Close that program (or another Deja Vu1 window) and start Deja Vu1 again,")
    print("  or start it on a different port, for example 8001:")
    print("    Windows (PowerShell):  $env:PORT=8001; py -3 start.py")
    print("    Mac or Linux:          PORT=8001 python3 start.py")
    print("  Then open http://localhost:8001")
    print("=" * 58, flush=True)
    sys.exit(PORT_IN_USE)


def main():
    # Set up before anything prints: a start without a window logs to a file,
    # and a paused window can't block a message.
    console.ensure_streams(storage.DATA_DIR, "server")
    console.buffered()
    console.disable_quick_edit()
    server = _bind()
    live_feed.start()
    modules.apply_environment()
    on_printer.setup()                     # on the U1 itself: the printer it runs on, added once
    tester.install_hooks()
    tester.note_update_result(readiness.last_update())
    # keep the AI guide in the data folder in step with this version
    your_changes.refresh_guide()
    # A saved printer that stops answering is looked for at a new address by
    # its serial number.
    threading.Thread(target=refind.watch, kwargs={"publish": live_feed.publish_event}, daemon=True,
                     name="refind").start()
    threading.Thread(target=app_updates.watch,
                     args=(lambda: _install_update(server), ),
                     daemon=True).start()
    threading.Thread(target=memory.watch, daemon=True).start()
    screen_video.start_offers(PORT)
    # A heads-up on the phone a few minutes before a print stops for a filament
    # change or pause (attention.py).
    threading.Thread(target=attention.watch, name="attention", daemon=True).start()
    # A file planned for a time (Confirm Print, Start at ...) starts then
    # (print_queue.start_due).
    threading.Thread(target=print_queue.watch, name="planned-starts", daemon=True).start()
    # AI keys saved before this computer's keyring was used move into it; a
    # keyring can take a moment.
    threading.Thread(target=ai_providers.protect_saved_keys, name="ai-keys", daemon=True).start()
    threading.Thread(target=ai_assistant.watch_loop, name="ai-watch", daemon=True).start()
    # Windows' Task Scheduler takes a second or more to answer, so ask it now.
    # A copy the launcher started stops once no page has been open for a while
    # and nothing is under way.
    threading.Thread(
        target=idle_stop.watch, args=(server.shutdown,), name="idle-stop", daemon=True
    ).start()
    print("=" * 58)
    print("  Deja Vu1 dashboard")
    print(f"  Open your browser at:  http://localhost:{PORT}")
    lan = discovery.home_address()
    if lan:
        print(f"  From a phone on the same Wi-Fi:  http://{lan}:{PORT}")
        _print_phone_qr(f"http://{lan}:{PORT}/")
    real = fleet.registered()
    if real and modules.is_enabled("printer_link"):
        print(f"  Connecting to {len(real)} printer(s) added by address;")
        print("  connection problems are printed here in words.")
    else:
        print("  No printer added yet: demo data is available, and a real")
        print("  printer can be added by address under Fleet > Add printer.")
    print("  Live updates every 250 ms over /api/live (WebSocket).")
    print("  Press Ctrl+C to stop.")
    print("=" * 58)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        # Let go of the port first. Left open, it accepted connections without
        # answering and a reload hung.
        server.server_close()
        cleanup = threading.Thread(target=_close_down, name="close-down", daemon=True)
        cleanup.start()
        cleanup.join(timeout=4)  # a stuck camera or printer can't hold up a restart
    if getattr(server, "update_restart", False):
        sys.exit(75)


# app_post.py calls these two. They live here because they read settings that
# tests and the launcher change on app itself.
app_post._install_update = _install_update
app_post.phone_link = phone_link

if __name__ == "__main__":
    main()
