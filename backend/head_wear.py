"""
head_wear.py
=====================

What each toolhead of the printer has been through, and the care Snapmaker's own guide asks for.

Four kinds of fact, each from one place and none made up:

  * Tool changes, retries and errors per head: the printer's own counters, read live. The printer keeps them; this
    module only reads them and remembers what they were when you recorded care, so it can say how many tool changes
    a head has made since.
  * Print hours per head: the hours of finished prints whose file says it used that head. A print whose file does not
    say which heads it uses is counted apart and never given to a head.
  * Care: two jobs per head with the intervals in Snapmaker's U1 core components maintenance guide: clean the pogo
    pins every 4 to 6 months, clean and grease the steel pins and balls quarterly. A month is counted as 30 days.
    Due soon starts at the shorter end (80 per cent of a single interval), overdue at the longer end, the same
    reading the printer-wide tasks use. Nothing else here is a threshold.
  * Your own limit, if you set one: "remind me after this many tool changes since the care". There is no default,
    because no published figure exists (the printer raises its own maintenance message, which is shown as it
    arrived).

Care is recorded by you, with the day it was done (today unless you say otherwise). A head with nothing recorded
says so instead of guessing a date. Records live in one small file per printer, demo and real apart.
"""

import datetime
import os
import threading
import time
import uuid

import error_codes
import logbook
import machines
import mock_moonraker
import storage

_DATA_DIR = storage.DATA_DIR
_lock = threading.Lock()

GUIDE = (
    "https://wiki.snapmaker.com/en/snapmaker_u1/troubleshooting/Core_Components_Maintenance_Guide"
)
VIDEO = "https://www.youtube.com/watch?v=EGfoaHfxalA"
MONTH_DAYS = 30
MAX_LOG = 200
MAX_LIMIT = 1000000

TASKS = [
    {
        "id": "pogo",
        "name": "Clean the pogo pins",
        "how": "Moisten a lint-free cloth with a drop or two of alcohol, wrap it round the tips of "
               "the pogo pins and wipe gently in one direction. Do not scrape them or rub back and "
               "forth.",
        "published": "cleaning every 4 to 6 months",
        "soon_days": 4 * MONTH_DAYS,
        "late_days": 6 * MONTH_DAYS,
    },
    {
        "id": "steel",
        "name": "Clean and grease the steel pins and balls",
        "how": "Wipe the steel pins and balls with a lint-free cloth lightly moistened with "
               "isopropanol or ethanol, then put a little grease at the arrow-marked places.",
        "published": "cleaning and lubrication quarterly",
        "soon_days": 72,
        "late_days": 90,
    },
]
_TASKS_BY_ID = {t["id"]: t for t in TASKS}
_RANK = {"ok": 0, "unrecorded": 1, "due_soon": 2, "overdue": 3}
# the printer's own "toolhead swapping reached its maintenance requirement"
SWAP_CODE = ("0523", "0037")


# ---------------------------------------------------------------------------
# What the printer and its history say now
# ---------------------------------------------------------------------------

def _count(value):
    return (int(value) if isinstance(value, (int, float)) and not isinstance(value, bool)
            and value >= 0 else None)


def counters(state):
    """{head: {tool_changes, retries, errors}} from the printer's state; a figure the printer does not give is None."""
    out = {}
    heads = (state or {}).get("toolheads")
    if not isinstance(heads, dict):
        return out
    for name in sorted(heads):
        d = heads[name] if isinstance(heads[name], dict) else {}
        out[str(name)] = {
            "tool_changes": _count(d.get("swaps")), "retries": _count(d.get("swap_retries")),
            "errors": _count(d.get("swap_errors"))
        }
    return out


def hours_by_head(history):
    """
    ({head: {hours, prints}}, {hours, prints} of the prints whose file does not name its heads). Failed and cancelled
    prints count: the head moved either way. A job without the flag (simulated printers) names its heads.
    """
    per, apart = {}, {"hours": 0.0, "prints": 0}
    for job in history or []:
        if not isinstance(job, dict):
            continue
        hours = job.get("print_duration_hours")
        hours = float(hours) if isinstance(hours, (int, float)) and hours >= 0 else 0.0
        if job.get("toolheads_known") is False:
            apart["hours"] += hours
            apart["prints"] += 1
            continue
        for head in job.get("toolheads_used") or []:
            row = per.setdefault(str(head), {"hours": 0.0, "prints": 0})
            row["hours"] += hours
            row["prints"] += 1
    for row in list(per.values()) + [apart]:
        row["hours"] = round(row["hours"], 2)
    return per, apart


def _printer_said(printer_id, demo):
    """The newest time the printer itself raised its toolhead maintenance message, or None."""
    newest = None
    try:
        rows = logbook.entries(printer_id, demo=demo).get("entries") or []
    except Exception:                      # noqa: BLE001 - a log that cannot be read is no message, never an error
        return None
    for entry in rows:
        parsed = error_codes.parse(((entry.get("incident") or {}).get("code")))
        if parsed and (parsed["module"], parsed["issue"]) == SWAP_CODE:
            at = str(entry.get("at") or "")
            if at and (newest is None or at > newest["at"]):
                title = (entry.get("incident") or {}).get("title")
                newest = {
                    "at": at, "code": parsed["code"], "title": title or "Toolhead Maintenance"
                }
    if newest:
        try:
            info = error_codes.describe(newest["code"])
        except Exception:                  # noqa: BLE001 - the table's words are a bonus; the message stands without them
            info = None
        words = info.get("details") if isinstance(info, dict) and info.get("known") else None
        newest["words"] = words if isinstance(words, str) and words else None
    return newest


# ---------------------------------------------------------------------------
# The records
# ---------------------------------------------------------------------------

def _path(printer_id):
    safe = "".join(c for c in str(printer_id) if c.isalnum() or c in "-_") or "default"
    return os.path.join(_DATA_DIR, f"head_wear.{safe}.json")


def _mode(demo):
    return "demo" if demo else "real"


def _load(printer_id, demo):
    data = storage.load_json(_path(printer_id), {})
    section = data.get(_mode(demo)) if isinstance(data, dict) else None
    if not isinstance(section, dict):
        section = {}
    heads = section.get("heads") if isinstance(section.get("heads"), dict) else {}
    limit = section.get("limit")
    limit = (limit if isinstance(limit, int) and not isinstance(limit, bool)
             and 0 < limit <= MAX_LIMIT else None)
    log = section.get("log") if isinstance(section.get("log"), list) else []
    return {"heads": heads, "limit": limit, "log": [e for e in log if isinstance(e, dict)]}


def _save(printer_id, demo, section):
    data = storage.load_json(_path(printer_id), {})
    if not isinstance(data, dict):
        data = {}
    data[_mode(demo)] = section
    storage.save_json(_path(printer_id), data)


def _parse_day(text):
    try:
        return datetime.date.fromisoformat(str(text)[:10])
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Reading it all together
# ---------------------------------------------------------------------------

def _task_view(task, record, now_counters, now_hours, limit, today):
    out = {
        "id": task["id"], "name": task["name"], "how": task["how"], "published": task["published"],
        "status": "unrecorded", "percent": None, "reason": None, "done_on": None,
        "days_since": None, "tool_changes_since": None, "hours_since": None
    }
    done_on = _parse_day((record or {}).get("done_on"))
    if done_on is None:
        out["reason"] = "No care is recorded for this head. Press Done when you last did it, or today if you do it now."
        return out
    days = max(0, (today - done_on).days)
    out["done_on"] = done_on.isoformat()
    out["days_since"] = days
    ratio = days / float(task["late_days"])
    status = ("overdue"
              if days >= task["late_days"] else "due_soon" if days >= task["soon_days"] else "ok")
    if days == 0:
        reasons = [f"Done today; Snapmaker's guide asks for {task['published']}"]
    elif days == 1:
        reasons = [
            f"1 day since {done_on.isoformat()}; Snapmaker's guide asks for {task['published']}"
        ]
    else:
        reasons = [
            f"{days} days since {done_on.isoformat()}; Snapmaker's guide asks for "
            f"{task['published']}"
        ]
    at = (record or {}).get("counters") or {}
    if (now_counters and at.get("tool_changes") is not None
            and now_counters.get("tool_changes") is not None):
        since = now_counters["tool_changes"] - at["tool_changes"]
        if since >= 0:
            out["tool_changes_since"] = since
            if since == 1:
                reasons.append("1 tool change since you recorded it")
            else:
                reasons.append(f"{since} tool changes since you recorded it")
            if limit:
                ratio = max(ratio, since / float(limit))
                if since >= limit and _RANK[status] < _RANK["overdue"]:
                    status = "overdue"
                elif since >= 0.8 * limit and _RANK[status] < _RANK["due_soon"]:
                    status = "due_soon"
                reasons.append(f"your limit is {limit}")
        else:
            reasons.append(
                "the printer's tool change count is lower than when you recorded it, so it was "
                "reset"
            )
    if now_hours is not None and (record or {}).get("hours") is not None:
        out["hours_since"] = round(max(0.0, now_hours - float(record["hours"])), 2)
    out["status"] = status
    out["percent"] = round(min(ratio, 1.5) * 100, 1)
    out["reason"] = "; ".join(reasons) + "."
    return out


def status(printer_id, demo, state=None, history=None, today=None, said=None):
    """
    Every head with its counters, its hours and its care, the printer's own message if there is one, and the
    worst state. `state`, `history`, `today` and `said` are for tests; left out, they are read from the printer.
    """
    if state is None:
        state = mock_moonraker.get_printer_state()
    if history is None:
        history = mock_moonraker.get_print_history()
    today = today or datetime.date.today()
    section = _load(printer_id, demo)
    now_counters = counters(state)
    per_hours, apart = hours_by_head(history)
    machine = (state or {}).get("machine") or {}
    u1 = machine.get("model") == machines.U1_ID
    names = sorted(set(now_counters) | set(section["heads"]))
    heads, worst, earliest = [], "ok", None
    for name in names:
        c = now_counters.get(name) or {}
        hours = per_hours.get(name) or {"hours": 0.0, "prints": 0}
        saved = section["heads"].get(name) if isinstance(section["heads"].get(name), dict) else {}
        tasks = []
        if u1:
            tasks = [
                _task_view(t, saved.get(t["id"]), c, hours["hours"], section["limit"], today)
                for t in TASKS
            ]
            for t in TASKS:
                stamp = (saved.get(t["id"]) or {}).get("recorded_at") or ""
                if earliest is None or stamp < earliest:
                    earliest = stamp
        care = max((t["status"] for t in tasks), key=lambda s: _RANK[s], default=None)
        if care and _RANK[care] > _RANK[worst]:
            worst = care
        heads.append({
            "head": name, "tool_changes": c.get("tool_changes"), "retries": c.get("retries"),
            "errors": c.get("errors"), "hours": hours["hours"], "prints": hours["prints"],
            "reported": any(v is not None for v in c.values()), "tasks": tasks, "care": care
        })
    if said is None:
        said = _printer_said(printer_id, demo)
    if said and u1 and earliest is not None and said["at"] <= earliest:
        said = None                       # every care you recorded came after the message
    return {
        "printer": printer_id, "demo": bool(demo), "u1": u1, "heads": heads,
        "limit": section["limit"], "other_prints": apart["prints"], "other_hours": apart["hours"],
        "printer_said": said if u1 else None, "worst": worst if u1 else None, "guide": GUIDE,
        "video": VIDEO, "log": list(reversed(section["log"]))[:20]
    }


# ---------------------------------------------------------------------------
# Recording
# ---------------------------------------------------------------------------

def mark_done(printer_id,
              demo,
              head,
              task_id,
              on=None,
              state=None,
              history=None,
              today=None,
              now=None,
              note=""):
    """
    Record care for one head. `on` is the day it was done (YYYY-MM-DD, today if left out, never in the future).
    The head's counters and hours are kept as they are now: the tool changes since are counted from this moment.
    """
    task = _TASKS_BY_ID.get(task_id)
    if task is None:
        raise ValueError("Unknown care task")
    if state is None:
        state = mock_moonraker.get_printer_state()
    if history is None:
        history = mock_moonraker.get_print_history()
    if ((state or {}).get("machine") or {}).get("model") != machines.U1_ID:
        raise ValueError(
            "Snapmaker's care guide is for the U1, so there is nothing to record on this printer")
    now_counters = counters(state)
    head = str(head or "")
    if head not in now_counters:
        raise ValueError("That printer does not report a head called " + (head[:20] or "(none)"))
    today = today or datetime.date.today()
    day = today if on in (None, "") else _parse_day(on)
    if day is None or len(str(on or today.isoformat())) < 10:
        raise ValueError("Give the day as year-month-day, like 2026-12-10")
    if day > today:
        raise ValueError("That day is in the future")
    if day < datetime.date(2020, 1, 1):
        raise ValueError("That day is too far back")
    per_hours, _ = hours_by_head(history)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S",
                          time.localtime(now if now is not None else time.time()))
    record = {
        "done_on": day.isoformat(), "recorded_at": stamp, "counters": dict(now_counters[head]),
        "hours": (per_hours.get(head) or {"hours": 0.0})["hours"]
    }
    with _lock:
        section = _load(printer_id, demo)
        section["heads"].setdefault(head, {})[task_id] = record
        section["log"].append({
            "id": uuid.uuid4().hex[:10], "head": head, "task": task_id, "task_name": task["name"],
            "done_on": record["done_on"], "recorded_at": stamp, "counters": record["counters"],
            "hours": record["hours"], "note": str(note or "")[:200]
        })
        section["log"] = section["log"][-MAX_LOG:]
        _save(printer_id, demo, section)
    return record


def set_limit(printer_id, demo, limit):
    """Your own tool change limit for care, or None for none. A whole number from 1 up."""
    if limit in (None, "", 0):
        value = None
    else:
        if (isinstance(limit, bool) or not isinstance(limit, (int, float)) or limit != int(limit)
                or not 0 < limit <= MAX_LIMIT):
            raise ValueError(
                f"The limit must be a whole number from 1 to {MAX_LIMIT}, or empty for none")
        value = int(limit)
    with _lock:
        section = _load(printer_id, demo)
        section["limit"] = value
        _save(printer_id, demo, section)
    return {"limit": value}


def across(printer_ids):
    """
    Every head of the printers given, the one with the most tool changes first (the printer's own count, so the numbers can be set side
    by side), each with its care and the day care was last recorded. A printer that cannot be read is left out; it never stops the others.
    """
    rows, printers = [], 0
    for pid in printer_ids:
        try:
            demo = not mock_moonraker.is_real(pid)
            with mock_moonraker.use_printer(pid):
                report = status(pid, demo)
            name = mock_moonraker.printer_name(pid)
        except Exception:                  # noqa: BLE001 - removed while this was made, or not answering
            continue
        printers += 1
        for head in report["heads"]:
            days = [t["done_on"] for t in head["tasks"] if t.get("done_on")]
            rows.append({
                "printer": pid, "name": name, "demo": demo, "u1": report["u1"],
                "head": head["head"], "tool_changes": head["tool_changes"],
                "retries": head["retries"], "errors": head["errors"], "care": head["care"],
                "last_care": max(days) if days else None
            })
    rows.sort(key=lambda r:
              (r["tool_changes"] is None, -(r["tool_changes"] or 0), str(r["name"]), r["head"]))
    worst = max((r["care"] for r in rows if r["care"]), key=lambda c: _RANK[c], default=None)
    return {"rows": rows, "printers": printers, "worst": worst}


def forget_printer(printer_id):
    """Delete a removed simulated printer's care records."""
    path = _path(printer_id)
    if os.path.exists(path):
        os.remove(path)


def reset():
    """Forget every care record (tests, and a clean start)."""
    for name in os.listdir(_DATA_DIR) if os.path.isdir(_DATA_DIR) else []:
        if name.startswith("head_wear.") or name.startswith(".head_wear."):
            os.remove(os.path.join(_DATA_DIR, name))
