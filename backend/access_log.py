"""
access_log.py
=============

A short record of what other devices asked this dashboard to do, and what it
refused, for Settings > Security. It answers "did something on my network
send a command, and was it me?".

What goes in:
  - a command (any POST) from a device that is not this computer, with the
    device's name when it is paired, its address and whether it worked;
  - a refusal: a device the access choice turned away, a web page that
    came from another site, or a name the dashboard does not answer to.

What stays out: anything from this computer itself, and the routine posts a
page or a sensor makes every few seconds (QUIET). Nothing here is ever sent
anywhere: the file is `access_log.json` in the data folder, kept to the
latest MAX_ENTRIES, and left out of backups (backup.NEVER_SAVED).

The same thing happening again within a minute adds to the first entry's
`count`, so a port scan or a phone's retry never fills the list.
"""

import os
import threading
from datetime import datetime

import storage

_DATA_DIR = storage.DATA_DIR
_PATH = os.path.join(_DATA_DIR, "access_log.json")
MAX_ENTRIES = 200
REPEAT_SECONDS = 60
# Posts a page or a sensor sends all the time. They are not "commands" in the sense this list is for.
QUIET = ("/api/tester/events", "/api/colorcheck/readings", "/api/benchtest/reading",
         "/api/pairing/status", "/api/live", "/api/app/alive")
_lock = threading.Lock()

KINDS = ("command", "refused")
REASONS = {
    "not_paired": "Not paired",
    "this_computer_only": "Only this computer is allowed",
    "other_site": "Came from another website",
    "wrong_name": "Used a name this dashboard does not answer to",
    "settings_command": "Sent a command that changes the printer's settings (only this computer "
                        "may)",
    "too_fast": "Sent commands faster than the limit",
}


def _entries():
    data = storage.load_json(_PATH, [])
    return data if isinstance(data, list) else []


def note(kind, route, status, address=None, device=None, agent=None, reason=None):
    """Add one line. Never raises: a record that cannot be written must not break the request it describes."""
    if kind not in KINDS or any(str(route or "").startswith(q) for q in QUIET):
        return
    try:
        now = datetime.now()
        line = {
            "at": now.isoformat(timespec="seconds"), "kind": kind,
            "route": str(route or "")[:120].split("?")[0], "status": int(status or 0),
            "address": str(address or "")[:64] or None, "device": str(device or "")[:40] or None,
            "agent": str(agent or "")[:60] or None, "reason": reason if reason in REASONS else None,
            "count": 1
        }
        with _lock:
            entries = _entries()
            last = entries[-1] if entries else None
            same = (last and all(
                last.get(k) == line[k]
                for k in ("kind", "route", "status", "address", "device", "reason")))
            if same:
                try:
                    age = (now - datetime.fromisoformat(last["at"])).total_seconds()
                except (KeyError, ValueError):
                    age = REPEAT_SECONDS + 1
                if age <= REPEAT_SECONDS:
                    last["count"] = int(last.get("count", 1)) + 1
                    last["at"] = line["at"]
                    storage.save_json(_PATH, entries)
                    return
            entries.append(line)
            storage.save_json(_PATH, entries[-MAX_ENTRIES:])
    except Exception:
        return


def recent(limit=40):
    """The newest entries first, with the words for a refusal's reason."""
    rows = list(reversed(_entries()))[:max(1, min(int(limit), MAX_ENTRIES))]
    return [dict(r, reason_words=REASONS.get(r.get("reason"))) for r in rows if isinstance(r, dict)]


def summary(hours=24):
    """How many commands from other devices and how many refusals in the last `hours`, for the Security card."""
    cutoff = datetime.now().timestamp() - hours * 3600
    commands = refused = 0
    for row in _entries():
        try:
            if datetime.fromisoformat(row["at"]).timestamp() < cutoff:
                continue
        except (KeyError, ValueError, TypeError):
            continue
        n = int(row.get("count", 1) or 1)
        if row.get("kind") == "command":
            commands += n
        elif row.get("kind") == "refused":
            refused += n
    return {"hours": hours, "commands": commands, "refused": refused}


def clear():
    with _lock:
        storage.save_json(_PATH, [])


def reset():
    """Useful for tests."""
    clear()
