"""
screen_remote.py: pick the look Deja Vu1's screen on the printer uses, from the computer, and watch what that screen shows.

How it reaches the printer (onprinter/dvscreen/remote.py is the other end):
  - Deja Vu1 keeps an ask in Moonraker's database (namespace "dejavu1", key "remote") with a new "id", "live_for" (seconds,
    at most ten minutes) and, to switch looks, "look". The screen reads it every two seconds. (A stock U1 answers an upload
    to its config root with 400 "Invalid root request", which is why an earlier upload-based ask failed there.)
  - While "live_for" lasts, the screen copies what it shows into Moonraker's logs root: `dejavu1-screen.png` and a small
    note, `dejavu1-screen.json`, whose "beat" goes up every few seconds. Deja Vu1 reads both through Moonraker.

Honest about age: the note's beat is compared with the last one this copy saw. A beat that hasn't moved for BEAT_STALE_S
means the screen stopped answering (it isn't installed, it is an older version, or it isn't running), and the answer says
so instead of showing an old picture as if it were live.

A simulated printer (the demo) gets a picture drawn here by the screen's own code, labelled demo; nothing goes anywhere.
"""
import json
import re
import threading
import time
import uuid

import screen_looks

# one press of Watch keeps the picture coming this long; the page asks again while it is open
WATCH_S = 180
MAX_WATCH_S = 600
BEAT_STALE_S = 12.0    # the screen rewrites its note every 3 s while watched
_lock = threading.Lock()
_seen = {}             # printer id -> {"beat": n, "at": monotonic time the beat last moved}
_demo = {"look": "enhanced", "until": 0.0}


def _seconds(value, default=WATCH_S):
    try:
        return max(0, min(MAX_WATCH_S, int(value)))
    except (TypeError, ValueError):
        return default


def ask_body(look=None, seconds=WATCH_S):
    """The bytes of remote.json: a fresh id each time, so the screen knows the ask is new."""
    ask = {"id": uuid.uuid4().hex[:16], "live_for": _seconds(seconds)}
    if look:
        ask["look"] = look
    return json.dumps(ask, separators=(",", ":")).encode("utf-8")


def check_look(key, choices=None):
    """A look key the screen could know: a built-in one, or one of the person's own (custom-<name>)."""
    if not isinstance(key, str) or not key or len(key) > 80:
        raise ValueError("Pick a look first")
    builtin = (list(getattr(screen_looks.screen_looks, "ORDER", []) or [])
               if screen_looks.screen_looks else [])
    allowed = set(builtin) | {c.get("key") for c in (choices or []) if isinstance(c, dict)}
    if (key in allowed
            or (key.startswith("custom-") and screen_looks._ID.match(key[len("custom-"):]))):
        return key
    raise ValueError("That isn't a look the printer's screen knows")


def builtin_looks():
    """The looks every copy of the screen has, for picking one before the screen has sent its own list."""
    if not screen_looks.screen_looks:
        return []
    labels = getattr(screen_looks.screen_looks, "BUILTIN", {})
    return [{"key": k, "label": str(labels.get(k, {}).get("label") or k)}
            for k in getattr(screen_looks.screen_looks, "ORDER", [])]


def read_note(printer_id, raw):
    """What the screen's note says, plus whether it is still live (its beat moved recently on this computer's clock)."""
    now = time.monotonic()
    note = None
    if raw:
        try:
            note = json.loads(raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else raw)
        except (ValueError, UnicodeDecodeError):
            note = None
    if not isinstance(note, dict):
        return {"seen": False, "live": False, "checking": False, "looks": builtin_looks()}
    beat = note.get("beat")
    with _lock:
        last = _seen.get(printer_id)
        if not last:
            last = _seen[printer_id] = {"beat": beat, "at": now, "moved": False}
        elif last["beat"] != beat:
            last.update(beat=beat, at=now, moved=True)
        quiet = now - last["at"]
        moved = last["moved"]
    # A note this copy has only seen once may be an old one left by a screen that stopped: it counts as live only once
    # its beat has moved while this copy was looking.
    live = bool(moved and note.get("live_left_s") and quiet < BEAT_STALE_S)
    checking = not moved and quiet < BEAT_STALE_S
    looks = [{"key": str(c.get("key"))[:80], "label": str(c.get("label") or c.get("key"))[:40]}
             for c in note.get("looks") or [] if isinstance(c, dict) and c.get("key")][:40]
    return {
        "seen": True, "live": live, "checking": checking, "quiet_s": round(quiet, 1),
        "look": note.get("look"), "showing": note.get("showing"), "page": note.get("page"),
        "asleep": bool(note.get("asleep")), "looks": looks, "live_left_s": note.get("live_left_s"),
        "picture_age_s": note.get("picture_age_s"), "frames": note.get("frames"),
        "version": note.get("version")
    }


# -- the connection log ---------------------------------------------------------------------------------------------------
# onprinter/scripts/net-keeper.sh writes one line per event ("2026-12-19 11:40:52 Wi-Fi is back after 49 s.") to
# Moonraker's logs folder while Deja Vu1's screen is on, and keeps it near 64 KB.
NETWORK_LOG = "dejavu1-network.log"
MAX_LOG_BYTES = 256 * 1024
MAX_LOG_LINES = 200
MAX_LOG_WORDS = 400
_STAMP = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (.*)$")


def read_network_log(raw):
    """{"found", "lines": [{"at", "words"}]} newest first; found is False when the printer has no log yet."""
    if raw is None:
        return {"found": False, "lines": []}
    text = raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else str(raw)
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m = _STAMP.match(line)
        at, words = (m.group(1), m.group(2)) if m else (None, line)
        lines.append({"at": at, "words": words[:MAX_LOG_WORDS]})
    return {"found": True, "lines": lines[-MAX_LOG_LINES:][::-1]}


def demo_network_log():
    """A made-up log for the practice printers, labelled demo, in the words the printer's helper writes."""
    rows = [
        "2026-12-19 09:02:11 Deja Vu1's screen is on, so Deja Vu1 now looks after the printer's "
        "Wi-Fi and SSH.",
        "2026-12-19 09:02:12 Wi-Fi power saving was on and is now off, so the printer answers the "
        "computer without delay.",
        "2026-12-19 09:02:12 On Wi-Fi at 192.168.1.50.",
        "2026-12-19 11:40:03 Wi-Fi dropped (the service says DISCONNECTED).",
        "2026-12-19 11:40:41 Wi-Fi has been down for 38 s, so it was asked to reconnect.",
        "2026-12-19 11:40:52 Wi-Fi is back after 49 s.",
    ]
    return dict(read_network_log("\n".join(rows).encode()), demo=True)


# -- the demo: a picture drawn here, never sent anywhere ----------------------------------------------------------------

def demo_state():
    with _lock:
        look, until = _demo["look"], _demo["until"]
    left = max(0, int(until - time.monotonic()))
    return {
        "seen": True, "live": left > 0, "checking": False, "quiet_s": 0.0, "look": look,
        "showing": look, "page": "home", "asleep": False, "looks": builtin_looks(),
        "live_left_s": left, "picture_age_s": 0.0, "frames": None, "version": None, "demo": True
    }


def demo_ask(look=None, seconds=WATCH_S):
    if look:
        check_look(look)
    with _lock:
        if look:
            _demo["look"] = look
        _demo["until"] = time.monotonic() + _seconds(seconds)
    return {"asked": True, "look": look, "watch_s": _seconds(seconds), "demo": True}


def demo_picture():
    look = _demo["look"]
    base = (getattr(screen_looks.screen_looks, "BUILTIN", {}).get(look)
            if screen_looks.screen_looks else None)
    return screen_looks.preview(dict(base or {}, base=look), "home-printing")
