"""
rate_limit.py
=============

A limit on how often one device may send commands (POST requests) to this
dashboard. It stops a runaway page, a script stuck in a loop or something
else on the network from hammering the printer with Pause, Resume or a move
a few hundred times a second. A person pressing buttons never gets near it.

How it counts: every address has a sliding window of WINDOW_SECONDS. Commands
that act on a printer (control, queue, fleet and print routes) are counted
apart from everything else and held tighter. Over the limit, the command is
answered with 429 and the seconds to wait; nothing reaches the printer.

What it never holds back: the emergency stop, Pause and Cancel (stopping a
print must always work), the routine posts a page or a sensor makes all the
time (access_log.QUIET) and anything not sent as a POST. The address is the
one the connection came from, never a header the sender can set. Everything
lives in memory; a restart starts the count again.

Set DEJAVU_RATE_LIMIT=0 to turn the limit off for one start, or 1 to turn it
on under the test runner (tests/test_security_printer.py does).
"""

import os
import sys
import threading
import time
from collections import deque

import access_log

WINDOW_SECONDS = 10.0
PRINTER_LIMIT = 60        # commands that act on a printer, per address per window
OTHER_LIMIT = 300         # every other command, per address per window
MAX_ADDRESSES = 512       # how many addresses are tracked at once (memory stays bounded)

PRINTER_PREFIXES = ("/api/printer/control/", "/api/queue/", "/api/fleet/", "/api/print/")
NEVER_HELD = ("/api/printer/control/estop", "/api/printer/control/pause",
              "/api/printer/control/cancel")

_lock = threading.Lock()
_seen = {}                # (address, kind) -> deque of times
_held = {"commands": 0}   # how many commands were answered 429 since the start


def enabled():
    """On, unless DEJAVU_RATE_LIMIT says no. Under the test runner it is off unless a test turns it on (as storage.py does for
    its data folder): the suite sends hundreds of commands a second from one address."""
    value = os.environ.get("DEJAVU_RATE_LIMIT")
    if value is None:
        return "unittest" not in sys.modules and "pytest" not in sys.modules
    return value.strip().lower() not in ("0", "false", "off", "no")


def limits():
    """What the Security card shows."""
    return {
        "window_seconds": int(WINDOW_SECONDS), "printer": PRINTER_LIMIT, "other": OTHER_LIMIT,
        "enabled": enabled()
    }


def kind(route):
    """'printer', 'other', or None for a command that is never held back."""
    route = str(route or "").split("?")[0]
    if route in NEVER_HELD or any(route.startswith(q) for q in access_log.QUIET):
        return None
    return "printer" if route.startswith(PRINTER_PREFIXES) else "other"


def check(address, route, now=None):
    """
    Count one command and say whether it may go on: (True, 0), or (False, seconds to wait).
    A command that is turned away is not counted again, so waiting the answer out always works.
    """
    which = kind(route)
    if which is None or not enabled():
        return True, 0
    now = time.monotonic() if now is None else now
    cap = PRINTER_LIMIT if which == "printer" else OTHER_LIMIT
    key = (str(address or "")[:64], which)
    with _lock:
        times = _seen.get(key)
        if times is None:
            if len(_seen) >= MAX_ADDRESSES:
                _forget_idle(now)
            times = _seen.setdefault(key, deque())
        while times and now - times[0] >= WINDOW_SECONDS:
            times.popleft()
        if len(times) >= cap:
            _held["commands"] += 1
            wait = WINDOW_SECONDS - (now - times[0])
            return False, max(1, int(wait) + (1 if wait % 1 else 0))
        times.append(now)
    return True, 0


def _forget_idle(now):
    """Called with the lock held when too many addresses are tracked: drop the ones with nothing recent."""
    for key in [k for k, t in _seen.items() if not t or now - t[-1] >= WINDOW_SECONDS]:
        del _seen[key]
    # still full: drop the least recently active
    while len(_seen) >= MAX_ADDRESSES:
        del _seen[min(_seen, key=lambda k: _seen[k][-1] if _seen[k] else 0)]


def held_count():
    return _held["commands"]


def reset():
    """For tests: forget every count."""
    with _lock:
        _seen.clear()
        _held["commands"] = 0
