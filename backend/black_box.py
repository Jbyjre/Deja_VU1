"""
The black box: what a print looked like just before it stopped.

While a real printer prints, the last seconds of camera pictures and readings are kept in this computer's memory and
thrown away as new ones come. When the print pauses, fails, is cancelled or reports a problem, the pictures from before
and a little after are written to disk with the readings beside them, so you can watch it happen. Every stop also adds
one line to a tally of which head was in use, which is kept when the pictures are not: one head that keeps stopping
prints shows up there.

Reads only. Nothing is sent to the printer and nothing leaves this computer; a recording is a file you may choose to
share. Practice printers record nothing by themselves; "Show an example" makes a drawn one, labelled as drawn.
"""

import base64
import html
import json
import os
import re
import shutil
import threading
import time
from collections import Counter, deque

import console
import mock_moonraker
import modules
import storage

_DATA_DIR = storage.DATA_DIR
MODULE = "black_box"
BEFORE_S = 45.0                 # kept in memory while printing
AFTER_S = 20.0                  # recorded after the stop
# between pictures: gentle on the printer, which also has a print to run
FRAME_S = 3.0
READING_S = 1.0
MAX_FRAME = 700 * 1024
# recordings on disk; the oldest goes first, one you keep does not count
KEPT = 12
TALLY = 200
COLD_C = 10.0                   # a head this far under its target is worth saying
CHANGE_S = 15.0                 # a head change this close to the stop is worth saying
# a pause or a cancel is often on purpose, so neither is held against a head
COUNTED = ("problem", "failed")
_ID = re.compile(r"[0-9]{8}-[0-9]{6}(-[0-9]+)?")

_lock = threading.RLock()
_boxes = {}                     # printer -> _Box


class _Box:
    """The last seconds of one printer, in memory."""

    def __init__(self):
        self.frames = deque()           # (time, bytes, mime)
        self.readings = deque()         # (time, reading)
        self.state = None
        self.codes = set()
        self.stop = None                # the stop being recorded: {"at", "kind", ...}
        self.asking = False             # a picture is on its way
        self.frame_at = 0.0
        self.no_picture = None          # why the last picture did not come

    def trim(self, now):
        since = (self.stop["at"] if self.stop else now) - BEFORE_S
        for kept in (self.frames, self.readings):
            while kept and kept[0][0] < since:
                kept.popleft()


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------

def _path(printer_id):
    return os.path.join(_DATA_DIR, f"black_box.{printer_id}.json")


def _folder(printer_id, record_id=None):
    if record_id is not None and not _ID.fullmatch(str(record_id)):
        raise ValueError("That recording no longer exists")
    return os.path.join(_DATA_DIR, "black_box", printer_id, record_id or "")


def _settings(printer_id):
    data = storage.load_json(_path(printer_id), {})
    data = data if isinstance(data, dict) else {}
    data.setdefault("on", True)
    data.setdefault("stops", [])
    return data


def set_options(printer_id, on=None):
    with _lock:
        data = _settings(printer_id)
        if on is not None:
            data["on"] = on is True
        storage.save_json(_path(printer_id), data)
        if not data["on"]:
            _boxes.pop(printer_id, None)


def _records(printer_id):
    """Newest first: [(id, record)]."""
    folder = _folder(printer_id)
    try:
        ids = sorted((d for d in os.listdir(folder) if _ID.fullmatch(d)), reverse=True)
    except OSError:
        return []
    found = ((rid, storage.load_json(os.path.join(folder, rid, "record.json"), None))
             for rid in ids)
    return [(rid, rec) for rid, rec in found if isinstance(rec, dict)]


def record(printer_id, record_id):
    """One recording with every reading."""
    rec = storage.load_json(os.path.join(_folder(printer_id, record_id), "record.json"), None)
    if not isinstance(rec, dict):
        raise ValueError("That recording no longer exists")
    return rec


def frame(printer_id, record_id, n):
    """(bytes, content type) of picture `n`, or None."""
    rec = record(printer_id, record_id)
    try:
        row = rec["frames"][int(n)]
        path = os.path.join(_folder(printer_id, record_id), os.path.basename(row["file"]))
        with open(path, "rb") as handle:
            return handle.read(), row["mime"]
    except (IndexError, KeyError, TypeError, ValueError, OSError):
        return None


def delete(printer_id, record_id):
    folder = _folder(printer_id, record_id)
    if not os.path.isdir(folder):
        raise ValueError("That recording no longer exists")
    shutil.rmtree(folder)


def keep(printer_id, record_id, on=True):
    with _lock:
        rec = record(printer_id, record_id)
        rec["kept"] = on is True
        storage.save_json(os.path.join(_folder(printer_id, record_id), "record.json"), rec)


def _prune(printer_id):
    loose = [rid for rid, rec in _records(printer_id) if not rec.get("kept")]
    for rid in loose[KEPT:]:
        shutil.rmtree(_folder(printer_id, rid), ignore_errors=True)


# ---------------------------------------------------------------------------
# Watching a print
# ---------------------------------------------------------------------------

def reading(state):
    """The part of a printer's state worth keeping every second."""
    heads = {}
    for name, head in (state.get("toolheads") or {}).items():
        heads[name] = [
            head.get("temperature"),
            head.get("target_temperature"),
            head.get("swaps"),
            head.get("swap_retries"),
            head.get("swap_errors")
        ]
    layer = state.get("layer") or {}
    return {
        "state": state.get("state"), "message": str(state.get("state_message") or "")[:160],
        "head": state.get("active_toolhead"), "heads": heads, "bed": [
            state.get("bed_temperature"), state.get("bed_target")
        ], "chamber": state.get("chamber_temperature"), "at": state.get("toolhead_position"),
        "layer": layer.get("current"), "layers": layer.get("total"),
        "progress": state.get("progress"), "link": not state.get("link_lost")
    }


def _problem(state, seen):
    """A problem the printer has just started to report, or None."""
    for row in state.get("problems") or []:
        if isinstance(row, dict) and row.get("code") and row["code"] not in seen:
            return {
                "code": row["code"],
                "title": str(row.get("title") or row.get("details") or row["code"])[:200]
            }
    return None


def watch(printer_id, state, publish=None, now=None):
    """Called with every reading of a real printer. Never waits for anything."""
    now = time.time() if now is None else now
    if state.get("never_connected"):
        return
    with _lock:
        box, word = _boxes.get(printer_id), state.get("state")
        if box is None:
            if (word != "printing" or not modules.is_enabled(MODULE)
                    or not _settings(printer_id)["on"]):
                return
            box = _boxes[printer_id] = _Box()
        if not modules.is_enabled(MODULE):
            _boxes.pop(printer_id, None)
            return
        before, box.state = box.state, word
        problem = _problem(state, box.codes)
        box.codes = {p.get("code") for p in state.get("problems") or [] if isinstance(p, dict)}
        if not box.readings or now - box.readings[-1][0] >= READING_S or before != word or problem:
            box.readings.append((now, reading(state)))
        kind = None
        if before == "printing" and word != "printing":
            kind = {"paused": "paused", "error": "failed", "ready": "cancelled"}.get(word)
        elif before == "paused" and word == "error":
            kind = "failed"
        if box.stop is None and (kind or (problem and before in ("printing", "paused"))):
            box.stop = {
                "at": now, "kind": "problem" if problem else kind,
                "file": state.get("current_file"), **(problem or {})
            }
        elif box.stop is not None:
            if problem and not box.stop.get("code"):
                box.stop.update(problem, kind="problem")
            elif kind == "failed" and box.stop["kind"] in ("paused", "cancelled"):
                box.stop["kind"] = "failed"
        box.trim(now)
        _want_picture(printer_id, box, now)
        if box.stop is not None and now - box.stop["at"] >= AFTER_S:
            stop, frames, readings = box.stop, list(box.frames), list(box.readings)
            box.stop = None
            threading.Thread(target=_save_quietly,
                             args=(printer_id, stop, frames, readings, publish),
                             daemon=True,
                             name=f"black-box-{printer_id}").start()
        elif box.stop is None and word not in ("printing", "paused"):
            # the print is over and nothing went wrong: nothing to keep
            _boxes.pop(printer_id, None)


def _want_picture(printer_id, box, now):
    if box.asking or now - box.frame_at < FRAME_S or not modules.is_enabled("camera"):
        return
    if box.state == "paused" and box.stop is None:
        return                                  # a long pause needs no pictures
    box.asking, box.frame_at = True, now
    threading.Thread(target=_take_picture,
                     args=(printer_id, box),
                     daemon=True,
                     name=f"black-box-eye-{printer_id}").start()


def _take_picture(printer_id, box):
    try:
        with mock_moonraker.use_printer(printer_id):
            data, mime = mock_moonraker.camera_snapshot()
        if data and len(data) <= MAX_FRAME:
            with _lock:
                box.frames.append((time.time(), data, mime))
                box.no_picture = None
    except Exception as exc:                    # noqa: BLE001 - no camera is a normal answer
        box.no_picture = str(exc)[:200]
    finally:
        box.asking = False


def save_now(printer_id):
    """Keep the last seconds although nothing went wrong."""
    with _lock:
        box = _boxes.get(printer_id)
        if box is None or not box.readings:
            raise ValueError("Nothing is being recorded. The black box runs while a print does")
        frames, readings = list(box.frames), list(box.readings)
        stop = {"at": time.time(), "kind": "asked", "file": None}
    return _save(printer_id, stop, frames, readings)


# ---------------------------------------------------------------------------
# Writing a recording
# ---------------------------------------------------------------------------

def _save_quietly(printer_id, stop, frames, readings, publish):
    try:
        rec = _save(printer_id, stop, frames, readings)
    except Exception as exc:                    # noqa: BLE001 - a full disk must not stop the live readings
        console.write(f"  black box on {printer_id}: the recording was not saved ({exc})\n")
        return
    if publish:
        publish({
            "type": "black_box", "printer": printer_id,
            "printer_name": mock_moonraker.printer_name(printer_id), "record": rec["id"],
            "kind": rec["kind"], "words": rec["words"], "frames": len(rec["frames"]), "demo": False
        })


def _last_before(readings, at):
    rows = [row for t, row in readings if t <= at + 0.5]
    return rows[-1] if rows else (readings[0][1] if readings else {})


def _save(printer_id, stop, frames, readings, practice=False):
    at = stop["at"]
    # The reading that announced the stop can already show heaters switched off: judge the last one while it printed.
    printing = [(t, r) for t, r in readings if t <= at and r.get("state") == "printing"]
    last = printing[-1][1] if printing else _last_before(readings, at)
    stem = time.strftime("%Y%m%d-%H%M%S", time.localtime(at))
    with _lock:
        rid, n = stem, 1
        while os.path.exists(_folder(printer_id, rid)):
            n += 1
            rid = f"{stem}-{n}"
        folder = _folder(printer_id, rid)
        os.makedirs(folder)
    kept = []
    for n, (t, data, mime) in enumerate(frames):
        name = f"f{n:03d}" + {"image/jpeg": ".jpg", "image/png": ".png"}.get(mime, ".svg")
        with open(os.path.join(folder, name), "wb") as handle:
            handle.write(data)
        kept.append({"t": round(t - at, 2), "file": name, "mime": mime})
    rec = {
        "id": rid, "at": round(at, 1), "kind": stop["kind"], "code": stop.get("code"),
        "title": stop.get("title"), "file": stop.get("file"),
        "printer_name": mock_moonraker.printer_name(printer_id), "practice": practice,
        "head": last.get("head"), "layer": last.get("layer"), "layers": last.get("layers"),
        "z": (last.get("at") or [None] * 3)[2], "progress": last.get("progress"), "kept": False,
        "frames": kept, "readings": [{"t": round(t - at, 2), **row} for t, row in readings]
    }
    rec["words"] = headline(rec)
    rec["signs"] = signs(rec)
    storage.save_json(os.path.join(folder, "record.json"), rec)
    if stop["kind"] in COUNTED or practice:
        _count(printer_id, rec)
    _prune(printer_id)
    return rec


def _count(printer_id, rec):
    row = {
        k: rec[k]
        for k in ("id", "at", "kind", "code", "title", "head", "layer", "file", "practice")
    }
    with _lock:
        data = _settings(printer_id)
        data["stops"] = ([row] + data["stops"])[:TALLY]
        storage.save_json(_path(printer_id), data)


# ---------------------------------------------------------------------------
# Saying what the readings show
# ---------------------------------------------------------------------------

_WORDS = {
    "failed": "The print failed", "paused": "The print paused",
    "cancelled": "The print was cancelled", "asked": "Kept because you asked",
    "example": "Example: a head change that went wrong"
}


def headline(rec):
    if rec["kind"] == "problem":
        return rec.get("title") or rec.get("code") or "The printer reported a problem"
    return _WORDS.get(rec["kind"], "The print stopped")


def signs(rec):
    """What the readings show, each as one sentence. Facts only: none of them says what caused the stop."""
    rows = [r for r in rec["readings"] if r["t"] <= 0]
    if not rows:
        return []
    out, printing = [], [r for r in rows if r.get("state") == "printing"] or rows
    last, head = printing[-1], printing[-1].get("head")
    temps = (last.get("heads") or {}).get(head) or [None] * 5
    if temps[0] is not None and temps[1] and temps[1] - temps[0] >= COLD_C:
        out.append(f"{head} was {temps[1] - temps[0]:.0f} °C below its target.")
    bed = last.get("bed") or [None, None]
    if bed[0] is not None and bed[1] and bed[1] - bed[0] >= COLD_C:
        out.append(f"The bed was {bed[1] - bed[0]:.0f} °C below its target.")
    # between two heads the carriage holds none
    held = [r for r in printing if r.get("head")]
    changes = [(b["t"], a["head"], b["head"])
               for a, b in zip(held, held[1:])
               if a["head"] != b["head"]]
    if changes and -changes[-1][0] <= CHANGE_S:
        t, old, new = changes[-1]
        out.append(f"The printer had changed from {old} to {new} {-t:.0f} s before.")
    elif last.get("head") is None:
        out.append("No head was on the carriage: it stopped during a head change.")
    first, final = rows[0].get("heads") or {}, rec["readings"][-1].get("heads") or {}
    for name in sorted(final):
        for index, what in ((4, "failed head change"), (3, "repeated head change")):
            a, b = (first.get(name) or [None] * 5)[index], final[name][index]
            if isinstance(a, (int, float)) and isinstance(b, (int, float)) and b > a:
                n = int(b - a)
                out.append(
                    f"The printer counted {n} {what}{'' if n == 1 else 's'} on {name} in this time."
                )
                break
    if any(r.get("link") is False for r in rows):
        out.append("The connection to the printer dropped in the last seconds.")
    if isinstance(last.get("layer"), int) and last["layer"] <= 2:
        out.append("It was still on the first layers.")
    return out


def pattern(stops):
    """Which head was in use when prints stopped, when that says something: {"head", "count", "of"} or None."""
    real = [s["head"] for s in stops if s.get("head") and s.get("kind") in COUNTED]
    if len(real) < 4:
        return None
    head, count = Counter(real).most_common(1)[0]
    return {"head": head, "count": count, "of": len(real)} if count * 2 > len(real) else None


def status(printer_id):
    """What the card shows. Reads only."""
    data = _settings(printer_id)
    practice = not mock_moonraker.is_real(printer_id)
    with _lock:
        box = _boxes.get(printer_id)
        live = ({
            "pictures": len(box.frames), "stopping": box.stop is not None,
            "no_picture": box.no_picture
        } if box else None)
    rows = [
        dict(
            {
                k: rec.get(k) for k in ("id", "at", "kind", "words", "code", "file", "head",
                                        "layer", "layers", "z", "kept", "practice")
            },
            pictures=len(rec.get("frames") or [])) for _rid, rec in _records(printer_id)
    ]
    stops = data["stops"]
    heads = Counter(s["head"] for s in stops if s.get("head"))
    return {
        "printer": printer_id, "practice": practice, "on": bool(data["on"]),
        "camera": modules.is_enabled("camera"), "recording": live, "records": rows,
        "stops": len(stops), "by_head": dict(sorted(heads.items())), "pattern": pattern(stops),
        "seconds": [int(BEFORE_S), int(AFTER_S)]
    }


def detail(printer_id, record_id):
    """A recording for the page. A drawn one carries its pictures inside, so it also plays where there is no server."""
    rec = record(printer_id, record_id)
    if rec.get("practice"):
        pictures = []
        for n in range(len(rec["frames"])):
            found = frame(printer_id, record_id, n)
            pictures.append(found[0].decode("utf-8", "replace") if found else "")
        rec["drawn"] = pictures
    return rec


# ---------------------------------------------------------------------------
# One file to share
# ---------------------------------------------------------------------------

_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s</title><style>
body{font:16px/1.5 system-ui,sans-serif;margin:0 auto;max-width:900px;padding:24px;background:#10141b;color:#e9edf3}
img{width:100%%;border-radius:10px;background:#000}input{width:100%%}h1{font-size:1.4rem;margin:.2em 0}
p{margin:.4em 0;color:#b8c1ce}li{margin:.2em 0}output{font-variant-numeric:tabular-nums}</style></head><body>
<h1>%(title)s</h1><p>%(sub)s</p><img id="p" alt="The camera picture at this moment"><input id="s" type="range" min="0" value="0"
aria-label="Moment"><p><output id="o"></output></p><ul>%(signs)s</ul>
<p>Recorded by Deja Vu1. %(note)s</p>
<script>const d=%(data)s,s=document.getElementById('s'),p=document.getElementById('p'),o=document.getElementById('o');
s.max=Math.max(0,d.pictures.length-1);function show(){const f=d.pictures[+s.value];if(!f){p.remove();return}
p.src=f.src;let r=d.readings[0];for(const x of d.readings)if(x.t<=f.t)r=x;
o.textContent=(f.t>0?'+':'')+f.t.toFixed(1)+' s'+(r?', '+[r.head,r.layer!=null?'layer '+r.layer:'',r.state].filter(Boolean).join(', '):'')}
s.oninput=show;const at=d.pictures.findIndex(f=>f.t>=0);s.value=at<0?s.max:at;show();</script></body></html>
"""


def share_page(printer_id, record_id):
    """(file name, bytes): one web page with the pictures and readings inside, to open anywhere or attach to a post."""
    rec = record(printer_id, record_id)
    pictures = []
    for n, row in enumerate(rec["frames"]):
        found = frame(printer_id, record_id, n)
        if found:
            pictures.append({
                "t": row["t"],
                "src": f"data:{found[1]};base64,{base64.b64encode(found[0]).decode()}"
            })
    readings = [{k: r.get(k) for k in ("t", "state", "head", "layer")} for r in rec["readings"]]
    where = ", ".join(
        str(x) for x in (rec.get("file"),
                         f"layer {rec['layer']} of {rec['layers']}" if rec.get("layer") else None,
                         f"{rec['head']} in use" if rec.get("head") else None,
                         time.strftime("%Y-%m-%d %H:%M", time.localtime(rec["at"]))) if x)
    data = json.dumps({"pictures": pictures, "readings": readings}).replace("<", "\\u003c")
    page = _PAGE % {
        "title": html.escape(rec["words"] + (f" ({rec['code']})" if rec.get("code") else "")),
        "sub": html.escape(where),
        "data": data,
        "signs": "".join(f"<li>{html.escape(s)}</li>" for s in rec["signs"]),
        "note": "The pictures are drawn, from a practice printer."
        if rec.get("practice")
        else "Pictures from the printer's own camera.",
    }
    return f"black-box-{rec['id']}.html", page.encode("utf-8")


# ---------------------------------------------------------------------------
# An example, on a practice printer
# ---------------------------------------------------------------------------

def example(printer_id):
    """A drawn recording of a head change that goes wrong, so the card can be tried without a failure."""
    if mock_moonraker.is_real(printer_id):
        raise ValueError("Examples are for practice printers")
    import timelapse
    with mock_moonraker.use_printer(printer_id):
        state = json.loads(json.dumps(mock_moonraker.get_printer_state(), default=str))
        job = mock_moonraker.get_current_job() or {}
    heads = state.get("toolheads") or {}
    names = sorted(heads) or ["T0"]
    old = state.get("active_toolhead") or names[0]
    new = next((n for n in names if n != old), old)
    at = time.time()
    layer = (state.get("layer") or {}).get("current") or 40
    state["layer"] = {
        "current": layer, "total": max(layer, (state.get("layer") or {}).get("total") or 0)
    }
    frames, readings = [], []
    for second in range(-int(BEFORE_S), int(AFTER_S) + 1):
        now = json.loads(json.dumps(state))
        stopped = second >= 0
        head = old if second < -6 else (None if second < -3 else new)
        now["active_toolhead"] = head
        now["state"] = "paused" if stopped else "printing"
        now["toolhead_position"] = [
            135 + 38 * ((second % 9) / 4 - 1) if head and not stopped else 210.0, 120.0,
            (state.get("toolhead_position") or [0, 0, 20])[2]
        ]
        for name in names:
            now["toolheads"][name]["target_temperature"] = 220.0 if name in (old, new) else 0.0
            now["toolheads"][name]["temperature"] = (220.0 if name == old else
                                                     219.0 if name == new else 32.0)
        warm = max(0.0, (-second - 3) * 0.9) if second < -3 else 0.0
        now["toolheads"][new]["temperature"] = round(203.0 - warm, 1) if not stopped else 201.0
        if second >= -1:
            now["toolheads"][new]["swap_retries"] = (now["toolheads"][new].get("swap_retries")
                                                     or 0) + 1
        readings.append((at + second, reading(now)))
        if second % int(FRAME_S) == 0:
            shown = dict(now, active_toolhead=head or new)
            frames.append((at + second, timelapse.simulated_frame(shown, job), "image/svg+xml"))
    stop = {"at": at, "kind": "example", "file": state.get("current_file")}
    return _save(printer_id, stop, frames, readings, practice=True)


def forget_printer(printer_id):
    with _lock:
        _boxes.pop(printer_id, None)
    shutil.rmtree(_folder(printer_id), ignore_errors=True)
    for path in (_path(printer_id), storage.prev_path(_path(printer_id))):
        if os.path.exists(path):
            os.remove(path)


def reset():
    """For tests."""
    with _lock:
        _boxes.clear()
