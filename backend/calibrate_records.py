"""
calibrate_records.py
====================

What the calibration helpers keep, per printer, in `<data>/calibrate.<printer>.json`: the heater tunings that were run, the
vibration compensation read or calibrated, and copies of the head offsets the printer reported, each with its date. Real and demo records
are kept apart (a `demo` flag, as in `mesh_history`), the newest are kept up to a limit and the oldest go first.

These are records of what the printer said. They are never written to the printer, and forgetting one only removes the record.
"""
import os
import threading
import time
import uuid

import calibrate_read
import mock_moonraker
import storage

_DATA_DIR = storage.DATA_DIR

MAX_KEPT = {"pid": 60, "shaper": 40, "offsets": 40}
KINDS = tuple(MAX_KEPT)

_lock = threading.RLock()


def _path(printer_id):
    safe = "".join(c for c in str(printer_id) if c.isalnum() or c in "-_") or "default"
    return os.path.join(_DATA_DIR, f"calibrate.{safe}.json")


def _load(printer_id):
    data = storage.load_json(_path(printer_id), {})
    data = data if isinstance(data, dict) else {}
    return {kind: [e for e in data.get(kind, []) if isinstance(e, dict)] for kind in KINDS}


def _save(printer_id, data, demo):
    for kind in KINDS:
        mine = sorted((e for e in data[kind] if bool(e.get("demo")) == bool(demo)),
                      key=lambda e: e.get("at", 0))
        drop = {e["id"] for e in mine[:-MAX_KEPT[kind]]} if len(mine) > MAX_KEPT[kind] else set()
        data[kind] = [e for e in data[kind] if e.get("id") not in drop]
    storage.save_json(_path(printer_id), data)


def _number(value, places=3):
    return (round(float(value), places) if isinstance(value, (int, float))
            and not isinstance(value, bool) and value == value else None)


def _entry(demo, now, **fields):
    row = {"id": uuid.uuid4().hex[:10], "at": int(now), "seen_at": int(now), "demo": bool(demo)}
    row.update(fields)
    return row


def add_pid(printer_id, demo, heater, label, target_c, values, kept, seconds=None, now=None):
    """Record a heater tuning. `values` is {"kp", "ki", "kd"} or None when the printer did not say; `kept` says whether the printer keeps it itself."""
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    now = int(now if now is not None else time.time())
    values = ({k: _number(values.get(k), 4)
               for k in ("kp", "ki", "kd")} if isinstance(values, dict) else None)
    with _lock:
        data = _load(printer_id)
        row = _entry(demo,
                     now,
                     heater=str(heater)[:40],
                     label=str(label)[:20],
                     target_c=_number(target_c, 1),
                     values=values,
                     kept=kept if isinstance(kept, bool) else None,
                     seconds=int(seconds) if isinstance(seconds, (int, float)) else None)
        data["pid"].append(row)
        _save(printer_id, data, demo)
    return row


def _axes(axes):
    out = {}
    for letter in ("x", "y"):
        a = (axes or {}).get(letter)
        if not isinstance(a, dict):
            continue
        row = {}
        for key in ("recommended", "selected", "now"):
            v = a.get(key)
            if (isinstance(v, dict) and isinstance(v.get("type"), str)
                    and _number(v.get("freq"), 1) is not None):
                row[key] = {"type": v["type"][:20], "freq": _number(v["freq"], 1)}
        fit = a.get("fit_for_selected")
        if isinstance(fit, dict):
            row["vibrations"], row["smoothing"] = (
                _number(fit.get("vibrations"), 1),
                _number(fit.get("smoothing"), 3),
            )
        row["default_used"] = bool(a.get("default_used"))
        if row.get("selected") or row.get("now"):
            out[letter] = row
    return out


def _same_axes(a, b):
    def pick(axes):
        return {k: (v.get("selected") or v.get("now")) for k, v in (axes or {}).items()}
    return pick(a) == pick(b) and bool(pick(a))


def add_shaper(printer_id, demo, source, axes, seconds=None, now=None):
    """
    Record the vibration compensation: `source` is "calibrated" (a run just ended) or "read" (the printer was asked what it uses). A "read"
    that equals the newest record only moves that record's `seen_at`. Returns {"entry", "new"}.
    """
    if source not in ("calibrated", "read"):
        raise ValueError("Unknown source for a vibration compensation record")
    axes = _axes(axes)
    if not axes:
        raise ValueError("There is no vibration compensation to keep: the printer gave no values")
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    now = int(now if now is not None else time.time())
    with _lock:
        data = _load(printer_id)
        mine = sorted((e for e in data["shaper"] if bool(e.get("demo")) == bool(demo)),
                      key=lambda e: e.get("at", 0))
        if source == "read" and mine and _same_axes(mine[-1].get("axes"), axes):
            mine[-1]["seen_at"] = now
            _save(printer_id, data, demo)
            return {"entry": mine[-1], "new": False}
        row = _entry(demo,
                     now,
                     source=source,
                     axes=axes,
                     seconds=int(seconds) if isinstance(seconds, (int, float)) else None)
        data["shaper"].append(row)
        _save(printer_id, data, demo)
    return {"entry": row, "new": True}


def keep_offsets(printer_id, demo, offsets, now=None):
    """Keep a copy of the head offsets the printer reports ({"T0": [x, y, z], ...}). The same figures as the newest copy only move its `seen_at`."""
    clean = {}
    for label in calibrate_read.HEADS:
        v = (offsets or {}).get(label)
        if (isinstance(v, (list, tuple)) and len(v) == 3
                and all(_number(x, 4) is not None for x in v)):
            clean[label] = [_number(x, 4) for x in v]
    if not clean:
        raise ValueError("The printer reports no head offsets, so there is nothing to keep")
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    now = int(now if now is not None else time.time())
    with _lock:
        data = _load(printer_id)
        mine = sorted((e for e in data["offsets"] if bool(e.get("demo")) == bool(demo)),
                      key=lambda e: e.get("at", 0))
        if mine and mine[-1].get("heads") == clean:
            mine[-1]["seen_at"] = now
            _save(printer_id, data, demo)
            return {"entry": mine[-1], "new": False}
        row = _entry(demo, now, heads=clean)
        data["offsets"].append(row)
        _save(printer_id, data, demo)
    return {"entry": row, "new": True}


def forget(printer_id, kind, entry_id, demo=False):
    """Remove one record. Only the record: nothing is sent to the printer."""
    if kind not in KINDS:
        raise ValueError("Unknown kind of record")
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    with _lock:
        data = _load(printer_id)
        kept = [
            e for e in data[kind]
            if not (e.get("id") == str(entry_id) and bool(e.get("demo")) == bool(demo))
        ]
        if len(kept) == len(data[kind]):
            raise ValueError("That record is not in the list")
        data[kind] = kept
        _save(printer_id, data, demo)
    return {"removed": str(entry_id), "kind": kind}


def listing(printer_id=None, demo=False):
    """Every record of this printer (real or demo), newest first; each copy of the head offsets carries its change from the copy before it."""
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    with _lock:
        data = _load(printer_id)
    out = {"printer": printer_id, "demo": bool(demo), "max": dict(MAX_KEPT)}
    for kind in KINDS:
        rows = sorted((e for e in data[kind] if bool(e.get("demo")) == bool(demo)),
                      key=lambda e: e.get("at", 0))
        shown = []
        for i, row in enumerate(rows):
            row = dict(row)
            if kind == "offsets":
                row["change"] = (calibrate_read.compare_offsets(rows[i - 1].get("heads"),
                                                                row.get("heads")) if i else None)
            shown.append(row)
        shown.reverse()
        out[kind] = shown
    return out


def latest(printer_id, kind, demo=False):
    """The newest record of a kind, or None."""
    rows = listing(printer_id, demo)[kind]
    return rows[0] if rows else None


def forget_printer(printer_id):
    """Delete a removed simulated printer's records."""
    path = _path(printer_id)
    for name in (path, os.path.join(os.path.dirname(path), "." + os.path.basename(path) + ".prev")):
        if os.path.exists(name):
            os.remove(name)


def reset():
    """Forget every record (tests, and a clean start)."""
    for name in os.listdir(_DATA_DIR) if os.path.isdir(_DATA_DIR) else []:
        if name.startswith("calibrate.") or name.startswith(".calibrate."):
            os.remove(os.path.join(_DATA_DIR, name))
