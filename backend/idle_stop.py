"""Stops Deja Vu1 when nobody is using it, so Python doesn't run all day after the
last window closed.

It stops once no page has been open on any device for IDLE_MINUTES and nothing
is under way: no print on a real printer, slice, engine install, app update or
time-lapse copy. The server then ends with exit code 0, as Stop Deja Vu1
does, and the launcher ends too. The offline page's Start button starts it
again (launch_link.py).

Only copies the launcher started do this (start.py sets DEJAVU_BACKGROUND=1).
DEJAVU_IDLE_MINUTES sets the wait for one start; 0 switches it off. With no
page open the live feed also slows down (live_feed.QUIET_TICK_SECONDS).

A print runs on the printer either way. What would be missed is what Deja Vu1
records while it watches, so it waits for a running print.
"""

import os
import sys
import threading
import time

import keep_awake

# short, since an 8 GB laptop shouldn't carry an unused server
IDLE_MINUTES = 5
CHECK_EVERY = 30                 # seconds between looks
# a page that polled (no WebSocket) this recently still counts as open
PAGE_GRACE = 90

_lock = threading.Lock()
_state = {"last_page": time.monotonic(), "sockets": 0, "since": time.monotonic(), "stopping": False}


def minutes():
    raw = os.environ.get("DEJAVU_IDLE_MINUTES", "")
    try:
        value = float(raw) if raw.strip() else IDLE_MINUTES
    except ValueError:
        value = IDLE_MINUTES
    return max(0.0, value)


def armed():
    """Does this copy stop when unused? True for a copy the launcher started."""
    return os.environ.get("DEJAVU_BACKGROUND") == "1" and minutes() > 0


# what counts as someone using it

def page_seen():
    """A page asked for something (the launcher's own checks are not counted; see app.py)."""
    with _lock:
        _state["last_page"] = time.monotonic()


def socket_opened():
    with _lock:
        _state["sockets"] += 1
        _state["last_page"] = time.monotonic()


def socket_closed():
    with _lock:
        _state["sockets"] = max(0, _state["sockets"] - 1)
        _state["last_page"] = time.monotonic()


def pages_open(now=None):
    now = time.monotonic() if now is None else now
    with _lock:
        return _state["sockets"] > 0 or now - _state["last_page"] < PAGE_GRACE


# what keeps it running with no page open

def busy():
    """What is under way. Each check runs on its own, so one that fails doesn't
    hide the others."""
    reasons = []

    def check(fn):
        try:
            words = fn()
        except Exception:  # an unknown answer counts as busy
            words = "a job whose state could not be read"
        if words:
            reasons.append(words)

    def printing():
        import live_feed
        import mock_moonraker
        names = []
        for pid in mock_moonraker.printer_ids():
            if not mock_moonraker.is_real(pid):
                continue
            state = (live_feed.snapshot(pid).get("state") or {}).get("state")
            if state in ("printing", "paused"):
                names.append(pid)
        return f"a print on {len(names)} printer{'s' if len(names) != 1 else ''}" if names else ""

    def slicing():
        import slicer_engine
        return "a slice" if slicer_engine.any_active() else ""

    def engine():
        import engine_installer
        with engine_installer._lock:
            return ("the slicing engine install"
                    if engine_installer._job.get("state") == "running" else "")

    def copies():
        import timelapse
        with timelapse._lock:
            return ("a time-lapse being copied" if any(
                j.get("state") == "running" for j in timelapse._keeps.values()) else "")

    def update():
        import app_updates
        return "an app update" if app_updates.job_running() else ""

    def video():
        import screen_video
        return screen_video.busy()

    for fn in (printing, slicing, engine, copies, update, video):
        check(fn)
    return reasons


# the watcher

def status(now=None):
    """For Settings > Updates, Desktop app: whether it stops when unused, and when."""
    now = time.monotonic() if now is None else now
    on = armed()
    with _lock:
        quiet_for = 0 if _state["sockets"] else max(0.0, now - _state["last_page"])
        since = _state["since"]
    idle_for = max(0.0, now - since)
    return {
        "armed": on, "minutes": minutes(),
        "started_by_launcher": os.environ.get("DEJAVU_BACKGROUND") == "1",
        "pages_open": pages_open(now), "quiet_seconds": round(quiet_for),
        "stops_in_seconds": round(
            max(0.0, minutes() * 60 - idle_for)) if on and not pages_open(now) else None,
        "busy": busy() if on else []
    }


def should_stop(now=None):
    """Called every CHECK_EVERY seconds. Counts the time with no page and nothing
    under way; True once it is long enough."""
    now = time.monotonic() if now is None else now
    if not armed():
        with _lock:
            _state["since"] = now
        return False
    if pages_open(now) or busy():
        with _lock:
            _state["since"] = now
        return False
    with _lock:
        return now - _state["since"] >= minutes() * 60


def watch(stop_server, log=None, sleep=time.sleep):
    """The background loop: once should_stop() says so, it says why and stops the server."""
    say = log or (lambda m: print(m, flush=True))
    while True:
        sleep(CHECK_EVERY)
        if sys.platform == "darwin":
            keep_awake.hold(busy())
        if should_stop():
            with _lock:
                if _state["stopping"]:
                    return
                _state["stopping"] = True
            say(f"  Stopping by itself: no Deja Vu1 page has been open for {minutes():g} minutes "
                "and nothing is under way. Open the dashboard or the installed app to start it "
                "again.")
            stop_server()
            return
