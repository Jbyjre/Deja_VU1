"""
day_plan.py: fit a print to your day.

A multi-colour or long print stops and waits for a person: at a filament change or a pause the file asks for, when a
spool runs short, and at the end, when the part has to come off the bed. Deja Vu1 already knows where each stop is in the
file (print_preview reads every pause with the file's own seconds to it) and how long the file takes (the slicer's
estimate). This module turns that into clock times for a start now, and finds the earliest start at which every stop
and the end land in the hours you are usually around. Confirm Print shows both and offers "Start at ..." next to the
usual start; the queue then starts the file at that time (print_queue, start_at). Nothing here ever stops a print or a
start: it is a plan you can take or leave.

Your hours are your own setting (day_plan.json): by default the hours outside the notification quiet hours, or 8:00 to
23:00. The browser sends its offset from UTC, so the clock times are yours even when Deja Vu1 runs on the printer.
"""

import json
import os
import threading
from datetime import datetime, timedelta, timezone

import storage

_PATH = os.path.join(storage.DATA_DIR, "day_plan.json")
_lock = threading.Lock()
STEP_MIN = 15                 # the start times tried, every quarter of an hour
LOOK_AHEAD_H = 36             # as far ahead as a start is looked for
DEFAULT_HOURS = {"from": 8, "to": 23}
_WHY = {
    "M600": "a filament change", "M601": "a pause the file asks for",
    "PAUSE": "a pause the file asks for"
}


# -- your hours ------------------------------------------------------------------------------------------------------

def _from_quiet_hours():
    try:
        import notifications
        s = notifications.get_settings()
        start, end = int(s["quiet_hours_start"]) % 24, int(s["quiet_hours_end"]) % 24
    except (ImportError, KeyError, TypeError, ValueError, OSError):
        return None
    if start == end:
        return None
    return {"from": end, "to": start}


def get_hours():
    """{"from", "to", "source": "yours" | "quiet hours" | "default"}: whole hours, and the span may wrap past midnight."""
    try:
        with open(_PATH, encoding="utf-8") as fh:
            saved = json.load(fh)
        return {"from": int(saved["from"]) % 24, "to": int(saved["to"]) % 24, "source": "yours"}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    quiet = _from_quiet_hours()
    if quiet:
        return dict(quiet, source="quiet hours")
    return dict(DEFAULT_HOURS, source="default")


def set_hours(start, end):
    try:
        start, end = int(start), int(end)
    except (TypeError, ValueError):
        raise ValueError("Pick the hours as whole numbers from 0 to 23")
    if not (0 <= start <= 23 and 0 <= end <= 23) or start == end:
        raise ValueError("Pick two different hours from 0 to 23")
    os.makedirs(os.path.dirname(_PATH), exist_ok=True)
    with _lock:
        tmp = _PATH + ".part"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"from": start, "to": end}, fh)
        os.replace(tmp, _PATH)
    return get_hours()


def around(dt, hours):
    """Is the clock time dt inside your hours? The span may wrap past midnight (20 to 2)."""
    h = dt.hour + dt.minute / 60.0
    a, b = hours["from"], hours["to"]
    return a <= h < b if a < b else (h >= a or h < b)


# -- the plan --------------------------------------------------------------------------------------------------------

def _file_facts(name):
    """(total seconds or None, stops [{"at_s" or None, "why", "after_layer"}], reason or None) from the file itself."""
    import file_library
    import print_preview
    hours = None
    try:
        hours = file_library.checked(name).get("estimated_hours")
    except (ValueError, OSError, LookupError, KeyError):
        hours = None
    if not hours:
        try:
            import gcode_tools
            import sample_files
            if name in sample_files.SAMPLES and name.lower().endswith(".gcode"):
                hours = gcode_tools.parse_metadata(
                    sample_files.build(name).decode("utf-8")).get("estimated_hours")
        except (ImportError, ValueError, KeyError, UnicodeDecodeError):
            hours = None
    preview = print_preview.for_library(name, allow_sample=True)
    if preview.get("reason") and not hours:
        return None, [], preview["reason"]
    timeline = (preview.get("timeline") or {}).get("seconds") or 0
    total = float(hours) * 3600.0 if hours else (float(timeline) or None)
    scale = (total / timeline) if (total and timeline) else None
    stops = []
    for p in ((preview.get("colour") or {}).get("pauses") or []):
        at = p.get("at_s")
        why = (("a hand swap: "
                + p["swap"]) if p.get("swap") else _WHY.get(p.get("command"), "a pause"))
        stops.append({
            "at_s": round(at * scale) if (scale and isinstance(at, (int, float))) else None,
            "why": why, "after_layer": p.get("after_layer")
        })
    return total, stops, None


def _short_spools(name, printer_id):
    """Heads whose spool, by your inventory, holds less than the file needs: the printer will pause for a new one."""
    try:
        import file_library
        import filament_inventory
        import gcode_tools
        import mock_moonraker
        analysis = file_library.checked(name)
        with mock_moonraker.use_printer(printer_id):
            state = dict(mock_moonraker.get_printer_state(), printer_id=printer_id)
        rows = filament_inventory.estimate_for_job(gcode_tools.required_filament(analysis), state)
    except Exception:          # the inventory is a help here, never a reason the plan fails
        return []
    return [{
        "toolhead": r["toolhead"], "grams_needed": r["grams_needed"],
        "grams_remaining": r["grams_remaining"]
    } for r in rows if r.get("status") == "short"]


def _busy_until(printer_id, now):
    """When the printer is printing, roughly when it is free again (now, when it isn't printing)."""
    try:
        import mock_moonraker
        import print_eta
        with mock_moonraker.use_printer(printer_id):
            state = mock_moonraker.get_printer_state()
        if state.get("state") in ("printing", "paused"):
            left = print_eta.remaining_hours(state)
            if left:
                return now + timedelta(hours=float(left)), state.get("current_file")
    except Exception:
        pass
    return None, None


def _option(kind, start, total, stops, hours):
    moments = []
    for s in stops:
        if s["at_s"] is None:
            continue
        at = start + timedelta(seconds=s["at_s"])
        moments.append({
            "what": s["why"], "after_layer": s.get("after_layer"), "at": at,
            "around": around(at, hours)
        })
    finish = start + timedelta(seconds=total)
    moments.append({
        "what": "the end: the part comes off the bed", "at": finish,
        "around": around(finish, hours), "end": True
    })
    return {"kind": kind, "start": start, "finish": finish, "moments": moments,
            "away": sum(1 for m in moments if not m["around"])}


def _round_up(dt, minutes=5):
    dt = dt.replace(second=0, microsecond=0)
    extra = (-dt.minute) % minutes
    return dt + timedelta(minutes=extra)


def _iso(dt, offset_min):
    """An instant for the browser: its UTC time in seconds, and the clock time it reads as."""
    utc = (dt - timedelta(minutes=offset_min)).replace(tzinfo=timezone.utc)
    return {
        "epoch": int(utc.timestamp()), "clock": dt.strftime("%H:%M"), "day": dt.strftime("%Y-%m-%d")
    }


def plan(name, printer_id=None, now_utc=None, offset_min=0):
    """
    The plan for printing `name` on a printer, in the browser's clock (offset_min = minutes east of UTC).
    {"file", "hours", "total_s", "stops", "short_spools", "busy_until", "options": [now, best?], "known"}
    """
    import mock_moonraker
    name = str(name or "")
    if not name:
        raise ValueError("Choose a file")
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    offset_min = max(-14 * 60, min(14 * 60, int(offset_min or 0)))
    now_utc = now_utc or datetime.now(timezone.utc)
    now = (now_utc.astimezone(timezone.utc).replace(tzinfo=None) + timedelta(minutes=offset_min))
    hours = get_hours()
    total, stops, reason = _file_facts(name)
    out = {
        "file": name, "hours": hours, "stops": len(stops),
        "short_spools": _short_spools(name, printer_id), "known": bool(total)
    }
    if not total:
        out.update(reason=reason
                   or "The file doesn't say how long it takes, so no clock times can be worked out")
        return out
    out["total_s"] = round(total)
    free, running = _busy_until(printer_id, now)
    first = _round_up(max(now, free) if free else now)
    if free:
        out["busy_until"] = dict(_iso(free, offset_min), file=running)
    options = [_option("now", first, total, stops, hours)]
    if options[0]["away"]:
        best = None
        step = timedelta(minutes=STEP_MIN)
        start = _round_up(first, STEP_MIN)
        while start < first + timedelta(hours=LOOK_AHEAD_H):
            cand = _option("best", start, total, stops, hours)
            if best is None or cand["away"] < best["away"]:
                best = cand
            if cand["away"] == 0:
                break
            start += step
        if best and best["away"] < options[0]["away"]:
            options.append(best)
    for o in options:
        o["start"], o["finish"] = _iso(o["start"], offset_min), _iso(o["finish"], offset_min)
        for m in o["moments"]:
            m["at"] = _iso(m["at"], offset_min)
    out["options"] = options
    out["unknown_stops"] = sum(1 for s in stops if s["at_s"] is None)
    return out
