"""Links that let a phone on the same Wi-Fi download one file from this computer
for a few minutes: Share on a library file or a time-lapse shows a QR code, and
the phone's camera opens the link.

- The key in the link is random (192 bits, `secrets.token_urlsafe`) and stays
  in memory. The list the page reads has a separate short id, so it can't be
  used to open a file.
- One link opens one file. It stores the kind and name that were shared, and
  the file is looked up again, with the library's name check, on each request.
- A link lasts `TTL_SECONDS` (ten minutes), `MAX_LIVE` can be open at once, and
  each can be stopped. A restart ends them all.
- Only the computer running Deja Vu1 can make one (`app_post.py` checks).

`app.py` serves the file and builds the address.
"""

import os
import re
import secrets
import threading
import time

import file_library
import timelapse

TTL_SECONDS = 600
MAX_LIVE = 12
KINDS = ("library", "timelapse")
MODULE_OF = {"library": "file_library", "timelapse": "timelapse"}
TOKEN_SHAPE = re.compile(r"[A-Za-z0-9_-]{32}")

_lock = threading.Lock()
_links = {}                      # key -> record; memory only, so a restart ends every link
_clock = time.time               # tests replace it


def _now():
    return _clock()


def _plain_name(name):
    """A file name safe inside a header: nothing that could end the quoted name or
    start a new header line."""
    return re.sub(r'[\x00-\x1f\x7f"\\/]', "_", str(name or ""))[:160] or "file"


def _resolve(kind, name, printer_id):
    """(path, content type, name shown to the phone) for something that can be
    shared. Raises ValueError otherwise."""
    if kind == "library":
        try:
            clean = file_library.clean_name(name)
        except ValueError as exc:
            raise ValueError(str(exc) or "That is not a file name the library can hold")
        path = os.path.join(file_library.FILES_DIR, clean)
        if not os.path.isfile(path):
            raise ValueError("That file is no longer in the library")
        return path, "application/octet-stream", clean
    if kind == "timelapse":
        try:
            path, ctype = timelapse.saved_video_path(printer_id, name)
        except FileNotFoundError:
            raise ValueError("That video is no longer kept on this computer")
        return path, ctype, str(name)
    raise ValueError("Only a library file or a kept time-lapse can be shared")


def _prune(now):
    for key in [k for k, v in _links.items() if v["expires"] <= now]:
        del _links[key]


def create(kind, name, printer_id=""):
    """Start sharing one thing. Returns the record with its `key`, for the
    address; this is the only place the key is given out. Raises ValueError
    when the thing can't be shared or too many links are open."""
    path, _ctype, shown = _resolve(kind, name, printer_id)
    now = _now()
    with _lock:
        _prune(now)
        if len(_links) >= MAX_LIVE:
            raise ValueError(
                "%d links are open. Stop one, or wait for one to run out, then share again."
                % MAX_LIVE)
        key = secrets.token_urlsafe(24)
        record = {
            "id": secrets.token_hex(4), "kind": kind, "name": str(name), "printer": str(printer_id
                                                                                        or ""),
            "shown": shown, "created": now, "expires": now + TTL_SECONDS, "opened": 0
        }
        _links[key] = record
        out = dict(record)
    out["key"] = key
    out["size"] = os.path.getsize(path)
    out["seconds"] = TTL_SECONDS
    return out


def open_for_download(key):
    """What the phone asked for: (path, content type, shown name, kind), or None
    when the key is unknown, ran out or the file is gone. Counts the request,
    so the page can show whether the phone fetched it."""
    if not isinstance(key, str) or not TOKEN_SHAPE.fullmatch(key):
        return None
    now = _now()
    with _lock:
        _prune(now)
        record = _links.get(key)
        if record is None:
            return None
        record["opened"] += 1
        kind, name, printer_id = record["kind"], record["name"], record["printer"]
    try:
        path, ctype, _shown = _resolve(kind, name, printer_id)
    except ValueError:
        return None
    return path, ctype, _plain_name(record["shown"]), kind


def listing():
    """What the page shows, without the keys."""
    now = _now()
    with _lock:
        _prune(now)
        rows = [{
            "id": v["id"], "kind": v["kind"], "name": v["name"],
            "seconds_left": max(0, int(v["expires"] - now)), "expires_at": v["expires"],
            "opened": v["opened"], "created": v["created"]
        } for v in _links.values()]
    return sorted(rows, key=lambda row: row["created"], reverse=True)


def stop(share_id):
    """End one link by its id. True when there was one."""
    with _lock:
        for key, record in list(_links.items()):
            if record["id"] == str(share_id):
                del _links[key]
                return True
    return False


def stop_all():
    with _lock:
        count = len(_links)
        _links.clear()
    return count


def reset():
    """For tests."""
    stop_all()
