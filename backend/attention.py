"""
attention.py: when the running print will next stop and wait for you, and a heads-up on your phone before it does.

A print with a filament change (M600), a pause (PAUSE, M601) or one of Deja Vu1's hand-swap pauses stops and waits for a
person. The file says where: print_preview reads every pause with the byte the printer reaches it at. The printer says
where it is now (Klipper's file_position), and print_eta turns both bytes into shares of the file's own print time and
knows how this print is running against it. So the time to the next stop is the time left, times the part of what is
left that comes before the stop. It is "about": the file's own timing, corrected by the print's pace, never invented.
Without a time track for the file the answer still names the stop and says the time isn't known yet.

The heads-up (watch) goes through the notification channels set up under Settings (ntfy, Discord, Telegram), once per
stop, a set number of minutes before it (DEFAULT_LEAD_MINUTES), for real printers only: a simulated print never messages
your phone. It respects quiet hours like every other normal alert.
"""

import threading
import time

import print_eta

DEFAULT_LEAD_MINUTES = 10
CHECK_EVERY_S = 30
_sent = set()            # (printer id, file, pause byte) already announced
_lock = threading.Lock()

_WHY = {
    "M600": "a filament change", "M601": "a pause the file asks for",
    "PAUSE": "a pause the file asks for"
}


def next_stop(state, printer_id, colour):
    """
    The next pause ahead of the printer in the file it is running, or None when there is none (or nothing prints).
    {"command", "after_layer", "why", "swap", "minutes" (None when unknown), "words"}
    """
    if not isinstance(state, dict) or state.get("state") not in ("printing", "paused"):
        return None
    pauses = (colour or {}).get("pauses") or []
    sync = state.get("sync") if isinstance(state.get("sync"), dict) else {}
    pos, size = sync.get("file_position"), sync.get("file_size")
    if not isinstance(pos, (int, float)):
        return None
    ahead = [p for p in pauses if isinstance(p.get("byte"), (int, float)) and p["byte"] > pos]
    if not ahead:
        return None
    stop = ahead[0]
    name = state.get("current_file")
    minutes = None
    now_share = print_eta.file_time_share(printer_id, name, pos, size)
    stop_share = print_eta.file_time_share(printer_id, name, stop["byte"], size)
    left_h = print_eta.remaining_hours(state)
    if now_share is not None and stop_share is not None and left_h is not None and now_share < 1:
        minutes = max(0.0, left_h * 60.0 * (stop_share - now_share) / (1.0 - now_share))
    why = (("a hand swap: "
            + stop["swap"]) if stop.get("swap") else _WHY.get(stop.get("command"), "a pause"))
    out = {
        "command": stop.get("command"), "after_layer": stop.get("after_layer"),
        "byte": stop["byte"], "why": why, "swap": stop.get("swap"),
        "minutes": round(minutes) if minutes is not None else None, "more_after": len(ahead) - 1
    }
    out["words"] = words(out)
    return out


def words(stop):
    if not stop:
        return ""
    when = ("in about %d minutes" % stop["minutes"] if stop["minutes"] and stop["minutes"] > 1
            else "in a minute or two" if stop["minutes"] is not None else "later in this print")
    layer = " after layer %d" % stop["after_layer"] if stop.get("after_layer") else ""
    return "The print stops for you %s%s, for %s." % (when, layer, stop["why"])


def heads_up_due(stop, lead_minutes=DEFAULT_LEAD_MINUTES):
    return bool(stop) and stop.get("minutes") is not None and stop["minutes"] <= lead_minutes


def check_once(
    printer_ids, read_state, read_colour, is_real, send, lead_minutes=DEFAULT_LEAD_MINUTES
):
    """One look at every printer; announce each stop that is close and was not announced. Returns what was sent."""
    sent = []
    for pid in printer_ids:
        if not is_real(pid):
            continue
        try:
            state = read_state(pid)
            if not state or state.get("state") != "printing":
                continue
            stop = next_stop(state, pid, read_colour(pid))
        # one printer that can't be read never stops the others' heads-ups
        except Exception:
            continue
        if not heads_up_due(stop, lead_minutes):
            continue
        key = (pid, state.get("current_file"), stop["byte"])
        with _lock:
            if key in _sent:
                continue
            _sent.add(key)
        message = "Heads up: %s (%s)" % (stop["words"], state.get("current_file") or "this print")
        try:
            send(message)
            sent.append(message)
        except (OSError, ValueError):
            pass
    return sent


def watch(sleep=time.sleep):
    """The background loop, started by app.main: one look every CHECK_EVERY_S seconds."""
    import fleet
    import mock_moonraker
    import modules
    import notifications
    import print_preview

    def read_state(pid):
        with mock_moonraker.use_printer(pid):
            return mock_moonraker.get_printer_state()

    def read_colour(pid):
        with mock_moonraker.use_printer(pid):
            got = print_preview.for_current()
        return got.get("colour") if isinstance(got, dict) else None

    while True:
        sleep(CHECK_EVERY_S)
        if not modules.is_enabled("printer_link"):
            continue
        ids = [p["id"] for p in fleet.registered()]
        check_once(ids, read_state, read_colour, mock_moonraker.is_real,
                   lambda m: notifications.notify(m))


def for_selected():
    """The selected printer's next stop, for GET /api/print/next-stop."""
    import mock_moonraker
    import print_preview
    state = mock_moonraker.get_printer_state()
    if state.get("state") not in ("printing", "paused"):
        return {"stop": None, "reason": "Nothing is printing"}
    got = print_preview.for_current()
    colour = got.get("colour") if isinstance(got, dict) else None
    if colour is None:
        return {"stop": None, "reason": "The file is still being read"}
    stop = next_stop(state, mock_moonraker.selected_printer_id(), colour)
    return {"stop": stop, "reason": None if stop else "No more stops in this print"}
