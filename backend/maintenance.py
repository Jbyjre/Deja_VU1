"""
maintenance.py
==============

The maintenance reminder engine. This is the fully working module of Deja Vu1
- it needs no extra hardware, only print history, so it runs today.

The idea in plain terms:
  * Every printer task (clean the nozzle, level the bed, check belt tension,
    lubricate the rails) should be repeated after a certain amount of use.
  * "Use" is measured three ways: hours printed, number of prints, or days
    passed on the calendar.
  * We read the print history, add up usage since the last time each task was
    marked done, and compare it against that task's threshold.
  * When usage passes the threshold, the task is due.
  * When the user clicks "mark as done", we write down the date and the
    printer's total hours at that moment. The counter effectively resets.

Nothing here talks to a printer directly. It asks mock_moonraker for history,
so swapping in a real printer later changes nothing in this file.
"""

import os
from datetime import datetime, timedelta

import mock_moonraker
from mock_moonraker import get_print_history
import storage

# Where the "when did I last do this task" records are saved. A plain JSON
# file keeps this dependency-free - no database to install.
_DATA_DIR = storage.DATA_DIR
_LOG_PATH = os.path.join(_DATA_DIR, "maintenance_log.json")


def _log_path():
    """
    Each printer in the fleet keeps its own maintenance log. The original
    (default) printer keeps the original file name, so an existing log is
    never lost when the fleet feature arrives.
    """
    printer_id = mock_moonraker.selected_printer_id()
    if printer_id == mock_moonraker.DEFAULT_PRINTER_ID:
        return _LOG_PATH
    return os.path.join(_DATA_DIR, f"maintenance_log.{printer_id}.json")


# ---------------------------------------------------------------------------
# Task definitions
# ---------------------------------------------------------------------------
# Each task can be limited by any combination of:
#   hours_threshold  - print hours since it was last done
#   prints_threshold - number of prints since it was last done
#   days_threshold   - calendar days since it was last done
# Whichever limit is hit first wins. Intervals are in the range Snapmaker and
# the wider Klipper community treat as reasonable for a well-used machine.

TASKS = [
    {
        "id": "nozzle_check",
        "name": "Nozzle check & clean",
        "description": "Inspect the nozzle tip for buildup and check for partial clogs.",
        "hours_threshold": 50,
        "prints_threshold": None,
        "days_threshold": None,
        "severity": "routine",
        "est_minutes": 10,
    },
    {
        "id": "bed_level",
        "name": "Bed leveling check",
        "description": "Re-run bed mesh calibration and confirm first-layer squish.",
        "hours_threshold": 80,
        "prints_threshold": 25,
        "days_threshold": None,
        "severity": "routine",
        "est_minutes": 15,
    },
    {
        "id": "belt_tension",
        "name": "Belt tension check",
        "description": "Check X and Y belt tension; a loose belt shows up as ringing on prints.",
        "hours_threshold": 200,
        "prints_threshold": None,
        "days_threshold": None,
        "severity": "important",
        "est_minutes": 20,
    },
    {
        "id": "lubrication",
        "name": "Rail & leadscrew lubrication",
        "description": "Wipe the linear rails and Z leadscrew, then re-apply grease.",
        "hours_threshold": None,
        "prints_threshold": None,
        "days_threshold": 60,
        "severity": "routine",
        "est_minutes": 15,
    },
    {
        "id": "dock_alignment",
        "name": "Toolhead dock alignment",
        "description": "Verify each toolhead picks up and drops off cleanly at its dock.",
        "hours_threshold": 120,
        "prints_threshold": 60,
        "days_threshold": None,
        "severity": "important",
        "est_minutes": 20,
    },
    {
        "id": "fan_clean",
        "name": "Fan & filter cleaning",
        "description": "Clear dust from part-cooling fans, hotend fan, and the air filter.",
        "hours_threshold": 150,
        "prints_threshold": None,
        "days_threshold": 90,
        "severity": "routine",
        "est_minutes": 10,
    },
    {
        # Not on a timer: this one comes due the moment a nozzle or hotend
        # is swapped (record_swap), because offsets and flow calibration no
        # longer describe the hardware that's installed.
        "id": "calibration",
        "name": "Recalibrate after a nozzle/hotend swap",
        "description": "Re-run toolhead offset and flow calibration so the new "
                       "nozzle lines up with the other toolheads.",
        "hours_threshold": None,
        "prints_threshold": None,
        "days_threshold": None,
        "event_triggered": True,
        "severity": "important",
        "est_minutes": 15,
    },
]

_TASKS_BY_ID = {t["id"]: t for t in TASKS}


# ---------------------------------------------------------------------------
# Reading and writing the maintenance log
# ---------------------------------------------------------------------------

def _default_log():
    """
    Build a starting log for a first run.

    The story we tell: the user did a full maintenance pass roughly halfway
    through their print history, and has printed plenty since. That produces a
    realistic mix - a few tasks overdue, one or two approaching, the rest fine
    - instead of everything reading either "brand new" or "all overdue".
    """
    history = get_print_history()

    if history and mock_moonraker.is_real(mock_moonraker.selected_printer_id()):
        # A real printer: when each task was really last done isn't known,
        # so counting starts now, from the printer's current totals. The
        # "maintenance pass halfway through" story below is for the
        # simulated printers only - it would invent a past for a real one.
        now = datetime.now().isoformat(timespec="seconds")
        hours = sum(job["print_duration_hours"] for job in history)
        return {
            "tasks": {
                t["id"]: {
                    "last_done_at": now,
                    "hours_at_last_done": round(hours, 2),
                    "prints_at_last_done": len(history),
                }
                for t in TASKS
            },
            "history": [],
        }

    if not history:
        # No prints at all yet: treat everything as done right now.
        now = datetime.now().isoformat(timespec="seconds")
        return {
            "tasks": {
                t["id"]: {
                    "last_done_at": now,
                    "hours_at_last_done": 0.0,
                    "prints_at_last_done": 0,
                }
                for t in TASKS
            },
            "history": [],
        }

    # Find the job at the midpoint of the history and use it as the moment
    # the maintenance pass happened.
    midpoint = len(history) // 2
    hours_at_midpoint = sum(
        job["print_duration_hours"] for job in history[:midpoint]
    )
    done_at = history[midpoint]["start_time"]

    entries = {
        task["id"]: {
            "last_done_at": done_at,
            "hours_at_last_done": round(hours_at_midpoint, 2),
            "prints_at_last_done": midpoint,
        }
        for task in TASKS
    }

    return {"tasks": entries, "history": []}


def _load_log():
    """Read the saved log from disk, creating it on the first run."""
    if not os.path.exists(_log_path()):
        log = _default_log()
        # A real printer's log starts from its history. Until that has
        # loaded the starting point isn't saved: saved early (at 0 hours),
        # every hour already on the printer would later count as "since last
        # done" and show every task overdue on the first connection.
        if mock_moonraker.history_loaded():
            _save_log(log)
        return log

    log = storage.load_json(_log_path(), None)
    if not isinstance(log, dict) or not isinstance(log.get("tasks"), dict):
        log = _default_log()
        _save_log(log)
        return log

    # If a new task was added to TASKS after the log was created, give it a
    # sensible starting point rather than crashing.
    for task in TASKS:
        if task["id"] not in log["tasks"]:
            log["tasks"][task["id"]] = _default_log()["tasks"][task["id"]]

    return log


def _save_log(log):
    """Write the log back to disk."""
    storage.save_json(_log_path(), log)


# ---------------------------------------------------------------------------
# Usage totals
# ---------------------------------------------------------------------------

def get_printer_totals():
    """
    Add up everything the printer has done, according to the print history.

    Failed and cancelled prints still count toward wear - the machine was
    moving and extruding either way - so they are included in the hours.
    Only completed prints count toward the "number of prints" totals, since
    that is what bed-leveling intervals are really tracking.
    """
    history = get_print_history()

    total_hours = sum(job["print_duration_hours"] for job in history)
    total_grams = sum(job["filament_used_grams"] for job in history)
    completed = [j for j in history if j["status"] == "completed"]
    failed = [j for j in history if j["status"] != "completed"]

    return {
        "total_print_hours": round(total_hours, 2),
        "total_prints": len(history),
        "completed_prints": len(completed),
        "failed_prints": len(failed),
        "total_filament_grams": round(total_grams, 1),
        "first_print": history[0]["start_time"] if history else None,
        "last_print": history[-1]["start_time"] if history else None,
    }


def _usage_since(entry):
    """
    Work out how much use has accumulated since a task was last done.

    `entry` is one record from the log. We compare the printer's running
    totals now against the totals recorded when the task was marked done.
    """
    totals = get_printer_totals()

    hours_since = max(0.0, totals["total_print_hours"] - entry["hours_at_last_done"])
    prints_since = max(0, totals["total_prints"] - entry["prints_at_last_done"])

    last_done = datetime.fromisoformat(entry["last_done_at"])
    days_since = max(0.0, (datetime.now() - last_done).total_seconds() / 86400.0)

    return {
        "hours_since": round(hours_since, 2),
        "prints_since": prints_since,
        "days_since": round(days_since, 1),
    }


def _evaluate_task(task, entry):
    """
    Decide the state of one task: ok, due soon, or overdue.

    For each limit the task defines, we compute how far through the interval
    we are as a percentage. The limit that is furthest along decides the
    task's status, because that is the one that will trip first.
      under 80%  -> ok
      80% - 100% -> due_soon
      over 100%  -> overdue
    """
    usage = _usage_since(entry)

    if task.get("event_triggered"):
        return _evaluate_event_task(task, entry, usage)

    # Each entry is (percent_through_interval, human readable reason).
    ratios = []

    if task["hours_threshold"]:
        pct = usage["hours_since"] / task["hours_threshold"]
        ratios.append((pct, f"{usage['hours_since']:.1f} of {task['hours_threshold']} print hours"))

    if task["prints_threshold"]:
        pct = usage["prints_since"] / task["prints_threshold"]
        ratios.append((pct, f"{usage['prints_since']} of {task['prints_threshold']} prints"))

    if task["days_threshold"]:
        pct = usage["days_since"] / task["days_threshold"]
        ratios.append((pct, f"{usage['days_since']:.0f} of {task['days_threshold']} days"))

    # The limit closest to being exceeded is the one that matters.
    top_pct, top_reason = max(ratios, key=lambda r: r[0])

    if top_pct >= 1.0:
        status = "overdue"
    elif top_pct >= 0.8:
        status = "due_soon"
    else:
        status = "ok"

    return {
        "id": task["id"],
        "name": task["name"],
        "description": task["description"],
        "severity": task["severity"],
        "est_minutes": task["est_minutes"],
        "status": status,
        "percent": round(min(top_pct, 1.5) * 100, 1),
        "reason": top_reason,
        "all_reasons": [r[1] for r in ratios],
        "last_done_at": entry["last_done_at"],
        "usage_since": usage,
    }


def _evaluate_event_task(task, entry, usage):
    """A task that is due only after something happened (a hardware swap)."""
    swap = entry.get("swap_pending")
    if swap:
        status, percent = "overdue", 100.0
        if swap["kind"] == "hotend":
            reason = (
                f"Hotend swapped on {swap['toolhead']} {swap['at'][:10]} - not recalibrated since"
            )
        else:
            reason = (
                f"Nozzle swapped on {swap['toolhead']} {swap['at'][:10]} - not recalibrated since"
            )
    else:
        status, percent = "ok", 0.0
        reason = "No nozzle or hotend swap recorded since the last calibration"
    return {
        "id": task["id"], "name": task["name"], "description": task["description"],
        "severity": task["severity"], "est_minutes": task["est_minutes"],
        "status": status, "percent": percent, "reason": reason, "all_reasons": [reason],
        "last_done_at": entry["last_done_at"], "usage_since": usage,
        "event_triggered": True, "swap": swap,
    }


SNOOZE_DAYS = (1, 3, 7)


def snooze(task_id, days):
    """Not now: hide a due task from the alerts for 1, 3 or 7 days. It stays listed in Care."""
    if not isinstance(task_id, str) or task_id not in _TASKS_BY_ID:
        raise ValueError(f"Unknown maintenance task: {task_id}")
    try:
        days = int(days)
    except (TypeError, ValueError):
        raise ValueError("Snooze for 1, 3 or 7 days")
    if days not in SNOOZE_DAYS:
        raise ValueError("Snooze for 1, 3 or 7 days")
    log = _load_log()
    until = (datetime.now() + timedelta(days=days)).isoformat(timespec="seconds")
    log["tasks"].setdefault(task_id, {})["snoozed_until"] = until
    _save_log(log)
    return get_status()


def record_swap(kind, toolhead, note="", nozzle=None):
    """
    Record that a nozzle or hotend was swapped. The calibration task becomes
    due straight away and stays due until it is marked done. With the new
    nozzle's size, that head's saved tool setup (tool_setup.py) takes it too,
    so slicing and the pre-print checks use the nozzle that is really fitted.
    """
    if kind not in ("nozzle", "hotend"):
        raise ValueError("kind must be 'nozzle' or 'hotend'")
    if toolhead not in mock_moonraker.TOOLHEADS:
        raise ValueError(f"Unknown toolhead: {toolhead}")
    setup_note = None
    if nozzle not in (None, ""):
        import layer_planner
        import tool_setup
        size = layer_planner._nozzle(nozzle)
        heads = tool_setup.get()["heads"]
        if len(heads) == 4:
            lo, hi = layer_planner.U1_LIMITS[size]
            for h in heads:
                if h["toolhead"] == toolhead:
                    h["nozzle"] = size
                    h["height"] = round(min(hi, max(lo, h["height"])), 2)
            tool_setup.save({"heads": heads})
            setup_note = f"{toolhead} now has a {size:g} mm nozzle in its tool setup"
        else:
            setup_note = "No tool setup saved for this printer yet: set the nozzle in the Slicer's Heads block"
        note = (f"{size:g} mm nozzle. " + (note or "")).strip()
    log = _load_log()
    now = datetime.now().isoformat(timespec="seconds")
    log["tasks"]["calibration"]["swap_pending"] = {"kind": kind, "toolhead": toolhead, "at": now}
    log["history"].append(
        {
            "task_id": "hardware_swap",
            "task_name": f"Hotend swapped on {toolhead}"
            if kind == "hotend"
            else f"Nozzle swapped on {toolhead}",
            "completed_at": now,
            "printer_hours_at_completion": get_printer_totals()["total_print_hours"],
            "note": note,
        }
    )
    _save_log(log)
    status = get_status()
    if setup_note:
        status["tool_setup"] = setup_note
    return status


# ---------------------------------------------------------------------------
# Public API - these three functions are what the dashboard calls
# ---------------------------------------------------------------------------

def get_status():
    """
    "What's due?"

    Returns every maintenance task with its current state, sorted so the most
    urgent appears first, plus the printer's overall usage totals.
    """
    log = _load_log()

    results = [
        _evaluate_task(task, log["tasks"][task["id"]])
        for task in TASKS
    ]

    # A snoozed task keeps its real status and stays on the list, but it doesn't
    # count as overdue (Needs you, printer cards, automations) until the snooze ends.
    now = datetime.now()
    for r in results:
        until = (log["tasks"].get(r["id"]) or {}).get("snoozed_until")
        try:
            r["snoozed_until"] = until if until and datetime.fromisoformat(until) > now else None
        except (TypeError, ValueError):
            r["snoozed_until"] = None

    # Sort by how far through the interval each task is, most urgent first.
    results.sort(key=lambda r: r["percent"], reverse=True)

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "totals": get_printer_totals(),
        "tasks": results,
        "summary": {
            "overdue": sum(
                1 for r in results if r["status"] == "overdue" and not r["snoozed_until"]
            ),
            "due_soon": sum(
                1 for r in results if r["status"] == "due_soon" and not r["snoozed_until"]
            ),
            "snoozed": sum(1 for r in results if r["snoozed_until"] and r["status"] != "ok"),
            "ok": sum(1 for r in results if r["status"] == "ok"),
        },
    }


def mark_done(task_id, note=""):
    """
    "Mark as done."

    Records that the user just performed a task. We save today's date and the
    printer's current totals, so the countdown for that task starts over from
    here. Returns the freshly recalculated status.
    """
    if not isinstance(task_id, str) or task_id not in _TASKS_BY_ID:
        raise ValueError(f"Unknown maintenance task: {task_id}")

    log = _load_log()
    totals = get_printer_totals()
    now = datetime.now().isoformat(timespec="seconds")

    log["tasks"][task_id] = {
        "last_done_at": now,
        "hours_at_last_done": totals["total_print_hours"],
        "prints_at_last_done": totals["total_prints"],
    }

    log["history"].append({
        "task_id": task_id,
        "task_name": _TASKS_BY_ID[task_id]["name"],
        "completed_at": now,
        "printer_hours_at_completion": totals["total_print_hours"],
        "note": note,
    })

    _save_log(log)
    return get_status()


def get_history(limit=50):
    """
    "Get history."

    Returns the log of completed maintenance tasks, newest first.
    """
    log = _load_log()
    return list(reversed(log["history"]))[:limit]


def reset_log():
    """Wipe the saved log and start over. Useful for demos and tests."""
    log = _default_log()
    _save_log(log)
    return log


def forget_printer(printer_id):
    """Delete a removed simulated printer's log (never the default printer's)."""
    if printer_id == mock_moonraker.DEFAULT_PRINTER_ID:
        return
    path = os.path.join(_DATA_DIR, f"maintenance_log.{printer_id}.json")
    if os.path.exists(path):
        os.remove(path)


def reset_all_logs():
    """Reset every printer's log, not just the selected one's."""
    for printer_id in mock_moonraker.printer_ids():
        with mock_moonraker.use_printer(printer_id):
            reset_log()


# ---------------------------------------------------------------------------
# Running this file directly prints a readable report in the terminal.
#   python3 backend/maintenance.py
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    _ICONS = {"overdue": "[!]", "due_soon": "[~]", "ok": "[ok]"}

    status = get_status()
    t = status["totals"]

    print("=" * 62)
    print("Deja Vu1 - Maintenance Report (simulated printer data)")
    print("=" * 62)
    print(f"Total print hours : {t['total_print_hours']}")
    print(f"Total prints      : {t['total_prints']} "
          f"({t['completed_prints']} completed, {t['failed_prints']} failed/cancelled)")
    print(f"Filament used     : {t['total_filament_grams']} g")
    print(f"History spans     : {t['first_print'][:10]} to {t['last_print'][:10]}")
    print()

    s = status["summary"]
    print(f"{s['overdue']} overdue | {s['due_soon']} due soon | {s['ok']} ok")
    print("-" * 62)

    for task in status["tasks"]:
        print(f"{_ICONS[task['status']]:5} {task['name']:32} {task['percent']:5.1f}%")
        print(f"      {task['reason']}  (~{task['est_minutes']} min)")

    print("-" * 62)
    done = get_history()
    if done:
        print("Recently completed:")
        for item in done[:5]:
            print(f"  {item['completed_at'][:10]}  {item['task_name']}")
    else:
        print("No maintenance tasks logged as done yet.")
    print("=" * 62)
