"""
security_headers.py
===================

The security headers the server sends with its pages, in one place so the
server, the tests, docs/security.md and Settings > Security all say the same
thing.

Content-Security-Policy (the page policy)
  A page may run scripts only from this dashboard's own files. That is what
  stops a web page or a model's metadata that slips a <script> or an onclick
  past an escape from running code: the browser refuses it. The page has no
  inline handlers and no inline scripts; the two small inline scripts of
  offline.html and welcome.html are allowed by their exact hash (inline_hashes),
  never by a blanket "unsafe-inline". Styles may be inline because screens set
  colours and sizes with style attributes; a style cannot run code.

  Images and video may come from any web address because the owner types the
  address of a camera stream (http://printer/...) and the error guides show
  pictures from the wiki. That does let a page ask another site for a picture;
  with no script allowed to run, that is the most it can do.

Permissions-Policy
  Browser powers the dashboard never asks for are switched off for it and for
  anything inside it (geolocation, microphone, payment, USB, HID,
  MIDI). The ones it does use are limited to its own address: the camera (a
  phone's AR preview), Web Serial (the colour checker over USB), fullscreen,
  clipboard-write (Copy buttons) and WebXR.
"""

import base64
import hashlib
import os
import re
import threading

PERMISSIONS_POLICY = ", ".join([
    "geolocation=()", "microphone=()", "payment=()", "usb=()", "hid=()", "midi=()", "camera=(self)",
    "serial=(self)", "fullscreen=(self)", "clipboard-write=(self)", "xr-spatial-tracking=(self)",
])

# What every reply carries besides the two policies above (app.DejaVuHandler.end_headers).
OTHER_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "SAMEORIGIN",
    "Referrer-Policy": "same-origin",
}

_HOST_OK = re.compile(r"^[A-Za-z0-9.\-]+(:\d{1,5})?$|^\[[0-9A-Fa-f:.]+\](:\d{1,5})?$")
_INLINE = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.S | re.I)
_RUNS = {"", "text/javascript", "application/javascript", "module"}
MAX_PAGE_BYTES = 2 * 1024 * 1024
_cache = {}
_lock = threading.Lock()


def page_policy(host=None, script_hashes=()):
    """The Content-Security-Policy for one of the dashboard's own pages.

    `host` is the Host header of the request (the server has already refused names it does not answer to); the live
    connection is allowed to that host only. Some browsers do not count the page's own address as covering ws://.
    """
    live = f" ws://{host} wss://{host}" if host and _HOST_OK.match(host) else ""
    scripts = "'self'" + "".join(f" 'sha256-{h}'" for h in script_hashes)
    return "; ".join([
        "default-src 'self'",
        f"script-src {scripts}",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob: http: https:",
        "media-src 'self' blob: http: https:",
        "font-src 'self' data:",
        f"connect-src 'self'{live}",
        "frame-src 'self' https://www.youtube-nocookie.com",
        "worker-src 'self' blob:",
        "manifest-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'self'",
    ])


def inline_hashes(path):
    """SHA-256 hashes (base64) of the page's inline scripts that run. A page that has none gives ()."""
    try:
        info = os.stat(path)
    except (OSError, TypeError, ValueError):
        return ()
    if not os.path.isfile(path) or info.st_size > MAX_PAGE_BYTES:
        return ()
    key = (path, info.st_mtime_ns, info.st_size)
    with _lock:
        if key in _cache:
            return _cache[key]
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except OSError:
        return ()
    found = []
    for attrs, body in _INLINE.findall(text):
        if re.search(r"\bsrc\s*=", attrs, re.I):
            continue
        kind = re.search(r"\btype\s*=\s*[\"']?([^\"'\s>]+)", attrs, re.I)
        if kind and kind.group(1).lower() not in _RUNS:
            continue                      # a data block (such as application/ld+json) never runs
        found.append(
            base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode("ascii"))
    result = tuple(found)
    with _lock:
        if len(_cache) > 64:
            _cache.clear()
        _cache[key] = result
    return result


def describe():
    """What the server sends, for Settings and the tests. The live-connection host is shown as the page's own."""
    return {
        "content_security_policy": page_policy("localhost:8000"),
        "permissions_policy": PERMISSIONS_POLICY, "other": dict(OTHER_HEADERS)
    }
