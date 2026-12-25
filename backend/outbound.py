"""Calls other devices and services (WLED, Home Assistant, ntfy, Discord,
Telegram) and returns the outcome as a dict:

    {"ok": True,  "status": 200, "body": <parsed JSON, text, or None>}
    {"ok": False, "status": 401 or None, "error": "Home Assistant refused ..."}

That covers a name that doesn't resolve, nothing listening, a timeout, a
cut-off answer, an error status (with the service's own reason if it sends one)
and a reply of the wrong kind.
"""

import http.client
import json
import socket
import ssl
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

MAX_REPLY = 1024 * 1024


def _host(url):
    parsed = urlparse(url)
    return parsed.netloc or url


def _reason_from(body):
    """The service's own words from an error body, where it gives them."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, AttributeError):
        text = body.decode("utf-8", "replace").strip() if isinstance(body, bytes) else ""
        return text[:200] if text and not text.startswith("<") else None
    if isinstance(data, dict):
        # Telegram {"description"}, Home Assistant {"message"}, Discord
        # {"message"}, ntfy {"error"}, WLED {"error"} (a code number).
        for key in ("description", "message", "error"):
            if data.get(key) not in (None, ""):
                return str(data[key])[:200]
    return None


def cause(exc):
    """The few words that go between brackets after "Couldn't reach ...",
    without an error number or a class name."""
    reason = getattr(exc, "reason", exc)
    if isinstance(reason, socket.gaierror):
        return "its address wasn't found"
    if isinstance(reason, ConnectionRefusedError):
        return "the connection was refused"
    if isinstance(reason, (socket.timeout, TimeoutError)):
        return "no answer in time"
    if isinstance(reason, ssl.SSLError):
        return "the secure connection failed"
    if isinstance(reason, OSError) and reason.strerror:
        return reason.strerror[0].lower() + reason.strerror[1:]
    return str(reason) or type(reason).__name__


def explain(exc, what, url, timeout):
    """Why a request failed, as a sentence. `what`: "the printer"."""
    return _capital(_reason(exc, what, url, timeout), what)


def _capital(words, what):
    """A sentence that starts with "the printer" gets its capital; a name such as
    go2rtc keeps its own."""
    return "T" + words[1:] if what.startswith("the ") and words.startswith("the ") else words


def _reason(exc, what, url, timeout):
    host = _host(url)
    reason = getattr(exc, "reason", exc)
    if isinstance(reason, socket.gaierror):
        name = urlparse(url).hostname or ""
        if "." in name and not name.endswith((".local", ".lan", ".home", ".internal")):
            return (f"Can't find '{name}'. Check this computer's internet connection, and the "
                    "address if you typed it")
        return f"Can't find '{urlparse(url).hostname}' on the network. Check {what}'s address"
    if isinstance(reason, ConnectionRefusedError):
        return f"{what} at {host} refused the connection. Is it on, and is that the right address and port?"
    if isinstance(reason, (socket.timeout, TimeoutError)):
        return f"No answer from {what} at {host} within {timeout:g} s"
    if isinstance(reason, ssl.SSLError):
        return f"The secure connection to {what} at {host} failed: {getattr(reason, 'reason', None) or reason}"
    if isinstance(exc, http.client.IncompleteRead):
        return f"{what}'s reply was cut off part-way"
    if isinstance(exc, (http.client.RemoteDisconnected, ConnectionResetError)):
        return f"{what} at {host} dropped the connection without answering"
    if isinstance(exc, http.client.HTTPException):
        return f"{what} at {host} answered with something that isn't HTTP. Is that the right port?"
    if isinstance(reason, OSError) and getattr(reason, "strerror", None):
        return f"Can't reach {what} at {host}: {reason.strerror}"
    return f"Can't reach {what} at {host}: {reason}"


def send(
    url, what, payload=None, raw=None, method=None, headers=None, timeout=5.0, expect_json=True
):
    """One request. `payload` is sent as JSON, `raw` as bytes. Network and server
    errors come back in the result."""
    if urlparse(str(url or "")).scheme not in ("http", "https"):
        # urlopen also opens file: and ftp: addresses. They are refused when
        # saved, and here once more.
        return {
            "ok": False, "status": None,
            "error": f"The address for {what} must start with http:// or https://"
        }
    data = (raw if raw is not None else
            (json.dumps(payload).encode("utf-8") if payload is not None else None))
    hdrs = dict(headers or {})
    if payload is not None and raw is None:
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(
        url, data=data, method=method or ("POST" if data is not None else "GET"), headers=hdrs
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(
                req, timeout=timeout
        ) as resp:  # nosec B310: send() refuses any scheme but http and https above
            body = resp.read(MAX_REPLY + 1)
            status = resp.status
            declared = resp.headers.get("Content-Length")
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read(4096)
        except (OSError, http.client.HTTPException):
            body = b""
        reason = _reason_from(body)
        if exc.code in (401, 403):
            words = (
                f"{what} refused the request ({exc.code}"
                + (f": {reason}" if reason else "")
                + "). Check the token or key saved for it"
            )
        elif exc.code == 404:
            words = f"{what} has nothing at that address (404)" + (f": {reason}" if reason else "")
        elif exc.code == 429:
            words = (
                f"{what} says too many messages, too fast (429). It takes them again shortly"
            )
        else:
            words = f"{what} answered {exc.code}" + (f": {reason}" if reason else f" {exc.reason}")
        return {"ok": False, "status": exc.code, "error": _capital(words, what)}
    except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError) as exc:
        return {"ok": False, "status": None, "error": explain(exc, what, url, timeout)}
    if len(body) > MAX_REPLY:
        return {
            "ok": False, "status": status,
            "error": _capital(f"{what}'s reply was far larger than expected", what)
        }
    if declared and declared.isdigit() and int(declared) != len(body):
        return {"ok": False, "status": status,
                "error": _capital(f"{what}'s reply was cut off part-way", what)}
    result = {"ok": True, "status": status, "ms": round((time.monotonic() - started) * 1000)}
    if not body:
        result["body"] = None
    elif expect_json:
        try:
            result["body"] = json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            start = body[:40].decode("utf-8", "replace").strip()
            return {
                "ok": False, "status": status, "other_page": True,
                "error": f"Something answered, but not {what} (the answer began \"{start}\"). "
                         "Check the address"
            }
    else:
        result["body"] = body.decode("utf-8", "replace")
    return result


def clip(text, limit, encoding=None):
    """Shorten text to a service's limit (characters, or bytes when `encoding` is
    given), marking the cut."""
    text = str(text)
    if encoding:
        raw = text.encode(encoding)
        if len(raw) <= limit:
            return text
        return raw[:limit - 3].decode(encoding, "ignore") + "..."
    return text if len(text) <= limit else text[:limit - 1] + "…"
