"""
print_queue.py
==============

A short, ordered list of files to print one after another on a printer.

Every start goes through the same Confirm Print gate as a manual start
(print_gate.py): when a print finishes and the queue is set to advance on
its own, the next file is checked first -
  clear    -> it starts
  confirm  -> it is held: there are warnings a person has to read
  blocked  -> it is held, with the reasons
so the queue can never start a print a person couldn't have started from
the confirm screen. Held items say exactly why they are waiting.

Bed clearance. When a print ends (finished, failed or cancelled), the
printer's bed is "awaiting_clear": something may still be on it. Nothing in
the queue starts on that printer, by hand or by itself, until someone
presses "Part removed, bed clear" for that printer and that print
(confirm_bed_clear). The confirmation names the print it is for, so one
given for an earlier print never clears a later one, and it is kept on disk,
so a restart neither loses the hold nor forgets the confirmation. A print
that starts any other way (Confirm Print, the printer's own screen) means
the bed is in use again.

Start at a time (day_plan.py, "Fit it to your day"). An item may carry start_at (seconds since 1970, UTC): it
waits until then and is started by start_due(), with the decision the person made when they planned it (confirmed,
and Print anyway if they chose it). A print that ended on this printer after they planned it is new to them, so its
bed hold still applies. Start next and the queue's own advance pass over an item whose time hasn't come. An item
more than LATE_S past its time (Deja Vu1 or the printer wasn't running then) is held for the person instead.

Stored per printer in backend/data/print_queue.json.
"""

import os
import threading
import time
import uuid
from datetime import datetime

import file_library
import mock_moonraker
import print_gate
import printer_control
import storage

_DATA_DIR = storage.DATA_DIR
_PATH = os.path.join(_DATA_DIR, "print_queue.json")
MAX_ITEMS = 20
_lock = threading.RLock()


def _load():
    if not os.path.exists(_PATH):
        return {}
    return storage.load_json(_PATH, {})


def _save(data):
    storage.save_json(_PATH, data)


def _queue(data, printer_id):
    return data.setdefault(printer_id, {"items": [], "auto_advance": False})


def _bed(q):
    """The printer's bed: {"state": "clear" | "awaiting_clear" | "in_use", ...}."""
    return q.get("bed") or {"state": "clear"}


def bed_state(printer_id=None):
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    with _lock:
        return dict(_bed(_queue(_load(), printer_id)))


def _awaiting_note(bed):
    when = (bed.get("ended_at") or "")[11:16]
    return (f"Waiting for the bed to be cleared after {bed.get('file') or 'the last print'}"
            f"{f' ({when})' if when else ''}. Press Part removed, bed clear when it is")


def print_ended(printer_id, filename, outcome="finished"):
    """
    A print ended on this printer (finished, failed or cancelled): its bed now
    waits to be cleared. A newer end replaces an older one, which is what
    makes a confirmation for the older print no longer count.
    """
    now = datetime.now().isoformat(timespec="seconds")
    with _lock:
        data = _load()
        q = _queue(data, printer_id)
        q["bed"] = {
            "state": "awaiting_clear", "file": filename, "outcome": outcome, "ended_at": now,
            "job_key": f"{filename or ''}|{now}"
        }
        _save(data)
        return dict(q["bed"])


def print_started(printer_id, filename):
    """A print started: whatever was on the bed has been dealt with, and the bed is in use."""
    with _lock:
        data = _load()
        q = _queue(data, printer_id)
        q["bed"] = {"state": "in_use", "file": filename,
                    "started_at": datetime.now().isoformat(timespec="seconds")}
        _save(data)


def confirm_bed_clear(printer_id=None, job_key=None):
    """
    Someone says the part is off and the bed is clear, for this printer and
    this print. Refused when it names another print than the one that ended
    last (a stale page, or another print has ended since). Then, when the
    queue advances by itself, the next file goes through Confirm Print.
    """
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    with _lock:
        data = _load()
        q = _queue(data, printer_id)
        bed = _bed(q)
        if bed["state"] != "awaiting_clear":
            raise ValueError("This printer isn't waiting for its bed to be cleared")
        if job_key != bed.get("job_key"):
            raise ValueError(f"That was for an earlier print. The last one to end here was "
                             f"{bed.get('file') or 'another print'}: check the bed again")
        q["bed"] = {
            "state": "clear", "file": bed.get("file"), "ended_at": bed.get("ended_at"),
            "cleared_at": datetime.now().isoformat(timespec="seconds"), "cleared_for": job_key
        }
        for item in q["items"]:
            if (item["status"] == "held"
                    and (item.get("note") or "").startswith("Waiting for the bed")):
                item.update(status="queued", note=None)
        _save(data)
        auto = q["auto_advance"]
    result = {"bed": bed_state(printer_id)}
    if auto:
        result["next"] = start_next(printer_id, automatic=True)
    return {**result, **get(printer_id)}


def get(printer_id=None):
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    with _lock:
        q = _queue(_load(), printer_id)
    return {"printer": printer_id, **q, "bed": dict(_bed(q))}


def add(filename, printer_id=None, start_at=None, override=False):
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("Choose a G-code file to queue")
    if file_library.kind_of(filename) != "gcode":
        raise ValueError("Only G-code files can be queued")
    if not file_library.exists(filename):
        raise ValueError(f"No file called {filename} in the library")
    with _lock:
        data = _load()
        q = _queue(data, printer_id)
        waiting = [i for i in q["items"] if i["status"] in ("queued", "held")]
        if len(waiting) >= MAX_ITEMS:
            raise ValueError(f"The queue holds at most {MAX_ITEMS} files")
        item = {"id": uuid.uuid4().hex[:8], "filename": filename, "status": "queued",
                "added_at": datetime.now().isoformat(timespec="seconds"), "note": None}
        if start_at is not None:
            item.update(start_at=_start_time(start_at), override=bool(override), confirmed=True,
                        planned_at=datetime.now().isoformat(timespec="seconds"))
        q["items"].append(item)
        _save(data)
    return get(printer_id)


def _start_time(value):
    try:
        at = float(value)
    except (TypeError, ValueError):
        raise ValueError("Pick a start time")
    if at != at or not time.time() - 600 <= at <= time.time() + 3 * 86400:
        raise ValueError("Pick a start time within the next three days")
    return int(at)


def _waiting_for_time(item, now=None):
    at = item.get("start_at")
    return isinstance(at, (int, float)) and at > (now if now is not None else time.time())


def transfer(item_id, from_printer, to_printer):
    """
    Move a waiting item to another printer's queue, all at once: it is
    either on the new queue and gone from the old one, or (on any refusal)
    exactly where it was. Returns (filename, the new queue).
    """
    with _lock:
        data = _load()
        source = _queue(data, from_printer)
        item = next((i for i in source["items"] if i["id"] == item_id), None)
        if item is None:
            raise ValueError("That item isn't in the queue any more")
        if item["status"] not in ("queued", "held"):
            raise ValueError("Only waiting items can be moved - that one has started or finished")
        filename = item["filename"]
        if file_library.kind_of(filename) != "gcode" or not file_library.exists(filename):
            raise ValueError(f"No G-code file called {filename} in the library")
        target = _queue(data, to_printer)
        if len([i for i in target["items"] if i["status"] in ("queued", "held")]) >= MAX_ITEMS:
            raise ValueError(f"The queue holds at most {MAX_ITEMS} files")
        source["items"] = [i for i in source["items"] if i["id"] != item_id]
        target["items"].append({
            "id": uuid.uuid4().hex[:8], "filename": filename, "status": "queued",
            "added_at": datetime.now().isoformat(timespec="seconds"), "note": None
        })
        _save(data)
    return filename, get(to_printer)


def remove(item_id, printer_id=None):
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    with _lock:
        data = _load()
        q = _queue(data, printer_id)
        before = len(q["items"])
        if any(i["id"] == item_id and i["status"] == "starting" for i in q["items"]):
            raise ValueError("That file is being started on the printer right now")
        q["items"] = [i for i in q["items"] if i["id"] != item_id]
        if len(q["items"]) == before:
            raise ValueError("That item isn't in the queue")
        _save(data)
    return get(printer_id)


def move(item_id, direction, printer_id=None):
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    if direction not in ("up", "down"):
        raise ValueError("direction must be up or down")
    with _lock:
        data = _load()
        items = _queue(data, printer_id)["items"]
        idx = next((n for n, i in enumerate(items) if i["id"] == item_id), None)
        if idx is None:
            raise ValueError("That item isn't in the queue")
        swap = idx - 1 if direction == "up" else idx + 1
        if 0 <= swap < len(items):
            items[idx], items[swap] = items[swap], items[idx]
            _save(data)
    return get(printer_id)


def set_auto_advance(enabled, printer_id=None):
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    with _lock:
        data = _load()
        _queue(data, printer_id)["auto_advance"] = bool(enabled)
        _save(data)
    return get(printer_id)


def clear_done(printer_id=None):
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    with _lock:
        data = _load()
        q = _queue(data, printer_id)
        q["items"] = [i for i in q["items"] if i["status"] in ("queued", "held")]
        _save(data)
    return get(printer_id)


STALE_CLAIM_S = 15 * 60


def _find(data, printer_id, item_id):
    return next((i for i in _queue(data, printer_id)["items"] if i["id"] == item_id), None)


def _settle(printer_id, item_id, **fields):
    """Record how a start ended, on the item as it is now (the queue may have changed meanwhile)."""
    with _lock:
        data = _load()
        item = _find(data, printer_id, item_id)
        if item is None:
            return None
        item.update(fields)
        _save(data)
        return dict(item)


def start_next(
    printer_id=None, confirmed=False, automatic=False, override=False, item_id=None, planned=False
):
    """
    Try to start the first waiting file. Returns what happened:
    {"started": item} or {"held": item, "gate": ...} or {"empty": True},
    or {"busy": True} when a start is already under way on this printer.

    The item is claimed ("starting") under the queue's lock, then the slow
    part - the gate, the upload to the printer, the start and its read-back,
    which with a real printer take seconds to minutes - runs without it, so
    no other queue (or this one's list) waits on a network. Two devices
    pressing "start next" at once start one print, not two.

    override=True is a person's Print anyway: it starts past Confirm Print's advice and a bed that may not be clear,
    never past the printer's own refusals. An automatic start never overrides: no one is there to decide.
    item_id picks one item; planned=True is start_due() starting it at the time the person chose, with their decision.
    """
    anyway = bool(override and confirmed and (planned or not automatic))
    printer_id = printer_id or mock_moonraker.selected_printer_id()
    now = datetime.now()
    with _lock:
        data = _load()
        q = _queue(data, printer_id)
        for i in q["items"]:
            if i["status"] == "starting":
                claimed = datetime.fromisoformat(i.get("claimed_at") or now.isoformat())
                if (now - claimed).total_seconds() < STALE_CLAIM_S:
                    return {"busy": True, "note": "A start is already under way on this printer",
                            **get(printer_id)}
                i.update(status="held",
                         note="The dashboard stopped while starting this - check the printer "
                         "before starting it again")
        if item_id:
            item = next(
                (i for i in q["items"] if i["id"] == item_id and i["status"] in ("queued", "held")),
                None)
        else:
            item = next((i for i in q["items"]
                         if i["status"] in ("queued", "held") and not _waiting_for_time(i)), None)
        if item is None:
            _save(data)
            return {"empty": True, **get(printer_id)}
        bed = _bed(q)
        if (planned and bed["state"] == "awaiting_clear"
                and (bed.get("ended_at") or "") > (item.get("planned_at") or "")):
            item.update(
                status="held",
                note="A print ended on this printer after you planned this one, so the bed may "
                "not be clear. " + _awaiting_note(bed))
            _save(data)
            return {"held": dict(item), "bed_clear_needed": True, **get(printer_id)}
        if bed["state"] == "awaiting_clear" and not anyway:
            # Never started over a part still on the bed unless a person says so (Print anyway).
            item.update(status="held", note=_awaiting_note(bed))
            _save(data)
            return {"held": dict(item), "bed_clear_needed": True, **get(printer_id)}
        previous = {"status": item["status"], "note": item.get("note")}
        item.update(status="starting", claimed_at=now.isoformat(timespec="seconds"))
        _save(data)
        item_id, filename = item["id"], item["filename"]

    try:
        with mock_moonraker.use_printer(printer_id):
            if not file_library.exists(filename):
                held = _settle(
                    printer_id, item_id, status="held", note="The file is no longer in the library"
                )
                return {"held": held, **get(printer_id)}
            gate = print_gate.summary(filename)
            passed = anyway and gate.get("can_override")
            if ((gate["verdict"] == "blocked" and not passed)
                    or (gate["verdict"] == "confirm" and not confirmed)):
                why = gate["blocking"] or gate["warnings"]
                held = _settle(printer_id, item_id, status="held",
                               note=("Blocked: " if gate["verdict"] == "blocked" else
                                     "Waiting for you to confirm: ") + "; ".join(why)[:300])
                return {"held": held, "gate": gate, **get(printer_id)}
            try:
                printer_control.start_print(
                    filename, confirmed=True, bed_clear=anyway, override=anyway
                )
            except (ValueError, mock_moonraker.PrinterCommandError, printer_control.PrintBlocked) as exc:
                held = _settle(
                    printer_id, item_id, status="held", note=f"The printer refused to start: {exc}"
                )
                return {"held": held, **get(printer_id)}
    except BaseException:
        # Anything unexpected: put the item back as it was, never stuck "starting".
        _settle(printer_id, item_id, **previous)
        raise
    started = _settle(printer_id, item_id, status="started",
                      started_at=datetime.now().isoformat(timespec="seconds"),
                      note="Started at the time you planned" if planned else
                      "Started automatically after the last print" if automatic else None)
    return {"started": started, **get(printer_id)}


LATE_S = 30 * 60                          # a planned start this late is not started by itself


def start_due(now=None):
    """Start every planned item whose time has come, on a printer that isn't printing. Returns what happened."""
    import modules
    if not modules.is_enabled("print_queue"):
        return []                         # the queue is switched off: nothing starts by itself
    now = now if now is not None else time.time()
    with _lock:
        data = _load()
        due = [(pid, i["id"], i) for pid, q in data.items() if isinstance(q, dict)
               for i in q.get("items", []) if i.get("status") == "queued"
               and isinstance(i.get("start_at"), (int, float)) and i["start_at"] <= now]
    done = []
    seen = set()
    for printer_id, item_id, item in due:
        if printer_id in seen:
            continue                      # one start per printer per round
        seen.add(printer_id)
        if now - item["start_at"] > LATE_S:
            # Deja Vu1 or the printer wasn't ready at the time: a print that starts hours later than chosen could
            # land in the night, which the plan was made to avoid. It waits for the person, who can press Start now.
            _settle(printer_id,
                    item_id,
                    status="held",
                    note="The planned time passed while Deja Vu1 or the printer "
                    "wasn't ready, so this waits for you. Start now starts it.")
            continue
        try:
            with mock_moonraker.use_printer(printer_id):
                if mock_moonraker.get_printer_state().get("state") in ("printing", "paused"):
                    continue              # it waits for the printer to be free
            done.append((printer_id,
                         start_next(printer_id,
                                    confirmed=bool(item.get("confirmed")),
                                    override=bool(item.get("override")),
                                    item_id=item_id,
                                    planned=True)))
        except (ValueError, KeyError, mock_moonraker.PrinterCommandError) as exc:
            _settle(printer_id,
                    item_id,
                    status="held",
                    note=f"Could not start at the planned time: {exc}")
    return done


def watch(sleep=time.sleep, every_s=30):
    """Runs start_due() every half minute for the life of the server."""
    while True:
        try:
            start_due()
        except Exception as exc:          # a bad round must not end the watch
            print(f"[queue] planned start check failed: {exc}")
        sleep(every_s)


def on_print_finished(printer_id, filename=None):
    """
    Called by the live feed when a print completes. The bed now waits to be
    cleared, so an automatic advance holds the next file until someone
    confirms it (see confirm_bed_clear).
    """
    print_ended(printer_id, filename, "finished")
    with _lock:
        data = _load()
        q = _queue(data, printer_id)
        for item in q["items"]:
            if item["status"] == "started":
                item["status"] = "done"
        _save(data)
        auto = q["auto_advance"]
    if auto:
        return start_next(printer_id, automatic=True)
    return None


def forget(printer_id):
    """Drop a removed printer's queue (the sandbox tidying up after itself)."""
    with _lock:
        data = _load()
        if data.pop(printer_id, None) is not None:
            _save(data)


def reset():
    with _lock:
        _save({})
