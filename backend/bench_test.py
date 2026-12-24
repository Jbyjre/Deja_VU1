"""The colour checker's bench test: known spools (reference/bench_spools.json), one white and one black reference that
apply to every reading, and every raw reading kept.

A reading arrives the same two ways as always: over Wi-Fi (the Pico posts it to /api/colorcheck/readings and
app_post.py hands a copy here) or over USB (the bench page reads the Pico and posts it to /api/benchtest/reading).
Pressing Measure collects the next readings as they arrive, so nothing depends on the page's timing. Nothing is
refused for being bright, dim or moving: the sensor's flags are kept and shown, and the reading counts.

Everything is kept in <data>/bench_test.json, written after every reading. Raw counts are stored, so colours are
worked out again from them whenever a reference is recorded. Removing a measurement only hides it.
"""

import json
import os
import threading
import time

import bench_colour
import companion_sensor
import mock_moonraker
import sensor_calibration
import storage

_DATA_DIR = storage.DATA_DIR
_PATH = os.path.join(_DATA_DIR, "bench_test.json")
_SPOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reference", "bench_spools.json")
_lock = threading.RLock()
_live = {}          # the newest reading from any colour checker
_session = None     # the measurement or reference being collected
_last = None        # what the last finished collection was, for the page to announce
# when the bench page last asked: a new Wi-Fi sensor is given a head only while it is open
_page_seen = [0.0]
_finished = [0]

SKIP = 1              # the first reading after a press may still hold the scene from before it
DEFAULT_COUNT = 10
REFERENCE_COUNT = 5
MAX_COUNT = 30
# no reading for this long: the page says so (the sensor sends one about every two seconds)
QUIET_S = 8
PAGE_OPEN_S = 30
MAX_MEASUREMENTS = 3000
MAX_NOTE = 4000
TAGS = ("Looks right", "Looks wrong", "Too dark", "Too light", "Shiny or glare", "See-through",
        "It moved", "Held at an angle", "Room light on", "Test again")
HEADS = ("T0", "T1", "T2", "T3")
KINDS = ("spool", "white", "dark")


def reset():
    """Forget what is held in memory (tests)."""
    global _session, _last
    with _lock:
        _live.clear()
        _session = _last = None
        _page_seen[0] = 0.0


# -- the file ------------------------------------------------------------------------------------------------------

def catalogue():
    with open(_SPOOLS, encoding="utf-8") as fh:
        return json.load(fh)


def _empty():
    return {
        "version": 1, "references": [], "measurements": [], "spools": {}, "custom": [],
        "general_note": "", "next": 1, "saved_at": None
    }


def load():
    data = storage.load_json(_PATH, None)
    if not isinstance(data, dict):
        return _empty()
    for key, value in _empty().items():
        data.setdefault(key, value)
    return data


def _save(data):
    data["saved_at"] = int(time.time())
    storage.save_json(_PATH, data, indent=None)


def _new_id(data, prefix):
    number = data["next"]
    data["next"] = number + 1
    return "%s%d" % (prefix, number)


def spools(data):
    """The spools as they stand: the list that shipped, the person's own additions, and their corrections."""
    rows = []
    for row in catalogue()["spools"] + data["custom"]:
        if row.get("removed"):
            continue
        item = dict(row)
        kept = data["spools"].get(row["id"], {})
        if kept.get("edit"):
            item.update(kept["edit"])
            item["edited"] = True
        item["my_note"] = kept.get("note", "")
        item["tags"] = kept.get("tags", [])
        rows.append(item)
    return rows


# -- a reading comes in ----------------------------------------------------------------------------------------------

def observe(body, source, printer_id=None):
    """
    Keep a copy of one reading and give it to whatever is collecting. A Wi-Fi reading that is not well formed is left
    for the sensor route to refuse; a USB one is refused here, because this is the only place that sees it.
    """
    try:
        identity, reading, result = companion_sensor.parse(body)
    except ValueError:
        if source == "usb":
            raise
        return False
    with _lock:
        previous = _live.get("reading")
        if (previous and _live.get("identity") == identity
                and previous["captured_at"] >= reading["captured_at"]):
            return False  # a resend, or one older than what is already here
        if previous and _live.get("source") != source and previous["raw"] == reading["raw"] \
                and reading["received_at"] - previous["received_at"] < 1.5:
            return False  # the same reading down the cable and over Wi-Fi
        _live.update(identity=identity, reading=reading, source=source, monotonic=time.monotonic(),
                     printer_id=printer_id if source == "wifi" else None)
        if result:
            _live["command_result"] = result
        if source == "wifi":
            _give_a_head(printer_id, identity)
        _feed(identity, reading, source)
    return True


def _head_of(printer_id, identity):
    if not printer_id or not identity:
        return None
    return next((b["toolhead"] for b in companion_sensor.bindings(printer_id)
                 if all(b[key] == value for key, value in identity.items())), None)


def _give_a_head(printer_id, identity):
    """While the bench page is open, a new Wi-Fi sensor takes a free head by itself, so its brightness can be set."""
    if (not printer_id or time.monotonic() - _page_seen[0] > PAGE_OPEN_S
            or not mock_moonraker.is_real(printer_id)):
        return
    current = companion_sensor.bindings(printer_id)
    channel = (identity["device_id"], identity["channel_id"])
    if any((b["device_id"], b["channel_id"]) == channel for b in current):
        return
    taken = {b["toolhead"] for b in current}
    head = next((h for h in HEADS if h not in taken), None)
    if head is None:
        return
    try:
        with mock_moonraker.use_printer(printer_id):
            companion_sensor.configure({"version": 1, "simulated": False,
                                        "bindings": current + [dict(identity, toolhead=head)]})
    except ValueError:
        pass  # the sensor belongs to another printer: its readings still reach the bench


def _feed(identity, reading, source):
    session = _session
    if not session or (session["identity"] and session["identity"] != identity):
        return
    session["identity"] = identity
    session["heard"] = time.monotonic()
    if session["skip"] > 0:
        session["skip"] -= 1
        return
    session["source"] = source
    session["readings"].append(
        {
            "captured_at": reading["captured_at"],
            "received_at": round(reading["received_at"], 2),
            "raw": reading["raw"],
            "settings": reading["settings"],
            "flags": reading["quality_flags"],
            "info": reading["info"],
        }
    )
    if session["kind"] == "spool":
        _keep(session)  # what is here is saved at once, so a closed window loses nothing
    if len(session["readings"]) >= session["want"]:
        _finish()


def _keep(session):
    data = load()
    entry = next((m for m in data["measurements"] if m["id"] == session["id"]), None)
    if entry is None:
        entry = {
            "id": session["id"], "spool": session["spool"], "at": time.time(),
            "want": session["want"], "deleted": False, "done": False
        }
        data["measurements"].append(entry)
    entry.update(readings=session["readings"],
                 identity=session["identity"],
                 source=session["source"])
    _save(data)


def _finish(discard=False):
    global _session, _last
    session, _session = _session, None
    if not session:
        return None
    rows = session["readings"]
    result = {
        "kind": session["kind"], "spool": session["spool"], "n": len(rows), "id": session["id"],
        "discarded": discard or not rows, "warnings": []
    }
    if session["kind"] == "spool":
        data = load()
        entry = next((m for m in data["measurements"] if m["id"] == session["id"]), None)
        if entry is not None:
            if result["discarded"]:
                data["measurements"].remove(entry)
            else:
                entry["done"] = True
            _save(data)
    elif not result["discarded"]:
        result.update(_store_reference(session))
    _finished[0] += 1
    result["seq"] = _finished[0]
    _last = result
    return result


def mean_raw(readings):
    names = {name for r in readings for name in r["raw"]}
    out = {}
    for name in names:
        values = [r["raw"][name] for r in readings if name in r["raw"]]
        out[name] = round(sum(values) / len(values), 2)
    return out


def _store_reference(session):
    """White or black, averaged over its readings. It applies to every measurement, earlier ones too."""
    rows = session["readings"]
    settings = rows[-1]["settings"]
    same = [r for r in rows if sensor_calibration.same_settings(r["settings"], settings)]
    data = load()
    entry = {
        "id": _new_id(data, "w" if session["kind"] == "white" else "k"), "kind": session["kind"],
        "at": time.time(), "raw": mean_raw(same), "settings": settings,
        "identity": session["identity"], "readings": same, "source": session["source"]
    }
    entry["warnings"] = _reference_warnings(data, entry)
    data["references"].append(entry)
    _save(data)
    _share_with_heads(entry)
    return {"id": entry["id"], "n": len(same), "warnings": entry["warnings"]}


def _reference_warnings(data, entry):
    """What to know about a reference that was just kept. It is kept either way."""
    notes = []
    if any("saturated" in r["flags"] for r in entry["readings"]):
        notes.append(
            "Some of these readings were too bright to count. Press Fix brightness and record white "
            "again, or the colours will come out wrong." if entry["kind"] == "white" else
            "Some of these readings were too bright for a black reference: is the white card still "
            "there?")
    white = (entry if entry["kind"] == "white" else reference_for(data, "white", entry["settings"],
                                                                  entry["identity"]))
    try:
        notes += sensor_calibration.reference_notes(
            entry["identity"]["sensor_model"],
            entry["kind"],
            entry["raw"],
            entry["settings"],
            white=white and white["raw"],
        )["notes"]
        if entry["kind"] == "dark" and white:
            sensor_calibration.colour_from(entry["identity"]["sensor_model"], white["raw"],
                                           entry["raw"], white["raw"])
    except ValueError as error:
        notes.append(str(error))
    return notes


def _share_with_heads(entry):
    """The same references colour the dashboard's own card for every head this sensor is assigned to."""
    for printer_id, head in companion_sensor.bound_heads(entry["identity"]):
        try:
            sensor_calibration.record_reference(printer_id, head, entry["identity"], entry["kind"],
                                                entry["raw"], entry["readings"][-1]["captured_at"],
                                                entry["settings"])
        except ValueError:
            pass  # the card keeps what it had; the bench has its own copy


# -- the colour of a reading -------------------------------------------------------------------------------------------

def reference_for(data, kind, settings, identity):
    """The newest reference of this kind taken at these settings (this sensor's first, else any)."""
    rows = [r for r in data["references"] if r["kind"] == kind and not r.get("deleted")
            and sensor_calibration.same_settings(r["settings"], settings)]
    own = [r for r in rows if r["identity"] == identity]
    return (own or rows or [None])[-1]


def reference_for_latest(data, kind):
    rows = [r for r in data["references"] if r["kind"] == kind and not r.get("deleted")]
    return rows[-1] if rows else None


def _exposure(settings):
    s = settings or {}
    light = 0 if s.get("led") is False else s.get("led_ma", 1)
    return float(s.get("gain", 1)) * float(light
                                           or 1) * (s.get("atime", 0) + 1) * (s.get("astep", 0) + 1)


def strays(data):
    """
    Measurements that caught the strand before them: {id: the spool they really show}. Pressing Measure before the new
    strand is in gives one, and it looks like a wild miss. Only claimed when the counts repeat the spool measured just
    before and the same spool's next measurement is nothing like them, so a true pair of twins is left alone.
    """
    rows = sorted((m for m in data["measurements"] if m.get("readings") and not m.get("deleted")),
                  key=lambda m: m["at"])
    out = {}
    for before, row, after in zip(rows, rows[1:], rows[2:]):
        if row["spool"] == before["spool"] or after["spool"] != row["spool"]:
            continue
        old, here, new = (mean_raw(m["readings"]) for m in (before, row, after))
        if _alike(here, old, 0.05) and not _alike(here, new, 0.3):
            out[row["id"]] = before["spool"]
    return out


def _alike(first, second, within):
    """Do two sets of counts agree on every band, within this share?"""
    return all(abs(value - second.get(name, 0)) <= within * max(value, second.get(name, 0), 1)
               for name, value in first.items())


def black_for(data, settings, identity, but_not=None):
    """
    The black reference in force for these settings: the recorded one, lowered band by band by the darkest strands
    measured the same way (sensor_calibration.darkest says why). `but_not` leaves one spool's own strands out, so no
    spool ever corrects its own reading.
    """
    dark = reference_for(data, "dark", settings, identity)
    if not dark:
        return None
    left_out = strays(data)
    seen = [
        mean_raw(m["readings"])
        for m in data["measurements"]
        if m.get("done") and m.get("readings") and not m.get("deleted") and m["id"] not in left_out
        and m["spool"] != but_not and m["identity"] == identity
        and sensor_calibration.same_settings(m["readings"][-1]["settings"], settings)
    ]
    # The same guard as the live colour check: far below the reference is a light that failed, not a strand.
    seen = [
        raw for raw in seen if all(
            raw.get(name, 0) >= sensor_calibration.LIGHT_OUT * value
            for name, value in dark["raw"].items() if name.lower().startswith("f"))
    ]
    return dict(dark, raw=sensor_calibration.darkest(dark["raw"], seen))


def compute(data, raw, settings, identity, black=None):
    """
    The colour of one set of counts against the references: {"hex", "ratio", "approx", ...}, {"error": words}, or
    None before a white reference exists. `approx` means the brightness differed from the white reference's and the
    counts were scaled to match it. `black` is a black reference to use in place of the recorded one.
    """
    white = reference_for(data, "white", settings, identity)
    approx = False
    if white is None:
        rows = [r for r in data["references"] if r["kind"] == "white" and not r.get("deleted")]
        if not rows:
            return None
        white = rows[-1]
        factor = _exposure(white["settings"]) / (_exposure(settings) or 1)
        raw = {name: value * factor for name, value in raw.items()}
        approx = True
    dark = black or reference_for(data, "dark", white["settings"], identity)
    try:
        hex_colour, flags = sensor_calibration.colour_from(identity["sensor_model"], white["raw"],
                                                           dark and dark["raw"], raw)
    except ValueError as error:
        return {"error": str(error)}
    floor = {name.lower(): value for name, value in ((dark or {}).get("raw") or {}).items()}
    top = {name.lower(): value for name, value in white["raw"].items()}
    ratio = {}
    for name, value in raw.items():
        name = name.lower()
        span = top.get(name, 0) - floor.get(name, 0)
        if span > 0:
            ratio[name] = round(max(0.0, (value - floor.get(name, 0)) / span), 4)
    return {
        "hex": hex_colour, "flags": flags, "ratio": ratio, "approx": approx, "white": white["id"],
        "dark": dark and dark["id"]
    }


def measurement_view(data, entry, spool, corrected=True):
    """
    One measurement as it is shown: the mean reading's colour, how it compares, and how steady it was. `corrected`
    False leaves the black reference as it was recorded, for the before and after in the report.
    """
    readings = entry["readings"]
    raw = mean_raw(readings)
    settings = readings[-1]["settings"]
    black = black_for(data, settings, entry["identity"], but_not=spool["id"]) if corrected else None
    colour = compute(data, raw, settings, entry["identity"], black) or {}
    flags = {}
    for reading in readings:
        for flag in reading["flags"]:
            flags[flag] = flags.get(flag, 0) + 1
    out = {
        "id": entry["id"], "at": entry["at"], "n": len(readings), "done": entry.get("done", False),
        "hex": colour.get("hex"), "ratio": colour.get("ratio"),
        "approx": colour.get("approx",
                             False), "error": colour.get("error"), "raw": raw, "settings": settings,
        "flags": flags, "source": entry.get("source"), "compare": None, "noise": None
    }
    if out["hex"]:
        out["compare"] = bench_colour.compare(out["hex"], spool["hex"])
        out["noise"] = noise(data, readings, entry["identity"], out["hex"], black)
    return out


def noise(data, readings, identity, mean_hex, black=None):
    """The average difference (CIEDE2000) of each reading from the mean of them: how steady it was."""
    centre = bench_colour.lab(mean_hex)
    found = []
    for reading in readings:
        colour = compute(data, reading["raw"], reading["settings"], identity, black)
        if colour and colour.get("hex"):
            found.append(bench_colour.de2000(centre, bench_colour.lab(colour["hex"])))
    return round(sum(found) / len(found), 2) if found else None


# -- what the page asks ------------------------------------------------------------------------------------------------

def _reference_view(data, kind):
    rows = [r for r in data["references"] if r["kind"] == kind and not r.get("deleted")]
    if not rows:
        return None
    row = rows[-1]
    bands = [value for name, value in row["raw"].items() if name.lower().startswith("f")]
    scale = (row["settings"] or {}).get("full_scale")
    return {
        "id": row["id"], "at": row["at"], "n": len(row["readings"]), "settings": row["settings"],
        "warnings": row.get("warnings", []), "raw": row["raw"],
        "peak_percent": round(100.0 * max(bands) / scale, 1) if bands and scale else None
    }


def _session_view():
    session = _session
    if not session:
        return None
    since = session["heard"] or session["started"]
    return {
        "kind": session["kind"],
        "spool": session["spool"],
        "want": session["want"],
        "got": len(session["readings"]),
        "settling": session["skip"] > 0,
        "quiet_s": round(time.monotonic() - since, 1),
        "quiet": time.monotonic() - since > QUIET_S,
        "id": session["id"],
    }


def _live_view(data):
    reading = _live.get("reading")
    if not reading:
        return None
    identity = _live["identity"]
    colour = compute(data, reading["raw"], reading["settings"], identity) or {}
    whites = [r for r in data["references"] if r["kind"] == "white" and not r.get("deleted")]
    return {
        "age_s": round(time.monotonic() - _live["monotonic"], 1),
        "source": _live["source"],
        "printer_id": _live.get("printer_id"),
        "head": _head_of(_live.get("printer_id"), identity),
        "identity": identity,
        "captured_at": reading["captured_at"],
        "raw": reading["raw"],
        "settings": reading["settings"],
        "flags": reading["quality_flags"],
        "info": reading["info"],
        "hex": colour.get("hex"),
        "ratio": colour.get("ratio"),
        "command_result": _live.get("command_result"),
        "brightness_matches": sensor_calibration.same_settings(
            whites[-1]["settings"], reading["settings"]
        )
        if whites
        else True,
    }


def state():
    """Everything the bench page shows. It changes nothing on disk."""
    _page_seen[0] = time.monotonic()
    with _lock:
        data = load()
        rows = []
        for spool in spools(data):
            views = [measurement_view(data, m, spool) for m in data["measurements"]
                     if m["spool"] == spool["id"] and not m.get("deleted") and m.get("readings")]
            hidden = sum(1 for m in data["measurements"]
                         if m["spool"] == spool["id"] and m.get("deleted"))
            rows.append(dict(spool, measurements=views, hidden=hidden))
        return {
            "spools": rows, "references": {k: _reference_view(data, k) for k in ("white", "dark")
                                           }, "session": _session_view(), "last": _last,
            "live": _live_view(data), "tags": list(TAGS), "general_note": data["general_note"],
            "saved_at": data["saved_at"], "quiet_s": QUIET_S, "counts": {
                "spools": len(rows), "measured": sum(1 for r in rows if r["measurements"]),
                "measurements": sum(len(r["measurements"]) for r in rows),
                "readings": sum(v["n"] for r in rows for v in r["measurements"])
            }
        }


# -- what the page does ------------------------------------------------------------------------------------------------

def _object(body):
    if not isinstance(body, dict):
        raise ValueError("Send this as a JSON object")
    return body


def _text(value, limit, what):
    if (not isinstance(value, str) or len(value) > limit
            or any(ord(c) < 32 and c not in "\n\t" for c in value)):
        raise ValueError("%s: up to %d characters of plain text" % (what, limit))
    return value.strip()


def start(body):
    """Begin collecting: {"kind": "spool"|"white"|"dark", "spool": id, "count": n}. One already running is kept first."""
    global _session
    body = _object(body)
    kind = body.get("kind", "spool")
    if kind not in KINDS:
        raise ValueError("Choose a spool, the white reference or the black one")
    count = body.get("count", DEFAULT_COUNT if kind == "spool" else REFERENCE_COUNT)
    if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= MAX_COUNT:
        raise ValueError("Readings per press: a whole number from 1 to %d" % MAX_COUNT)
    with _lock:
        spool_id = body.get("spool") if kind == "spool" else None
        if kind == "spool":
            data = load()
            if not any(s["id"] == spool_id for s in spools(data)):
                raise ValueError("Pick a spool from the list")
            if len(data["measurements"]) >= MAX_MEASUREMENTS:
                raise ValueError(
                    "The bench file is full. Save the results, then remove old measurements.")
        if _session:
            _finish()
        session_id = None
        if kind == "spool":
            data = load()
            session_id = _new_id(data, "m")
            _save(data)
        _session = {
            "kind": kind, "spool": spool_id, "want": count, "skip": SKIP, "readings": [],
            "identity": None, "id": session_id, "started": time.monotonic(), "heard": None,
            "source": None
        }
        return _session_view()


def stop(body):
    """Stop collecting. What has arrived is kept unless {"discard": true}."""
    with _lock:
        return {"last": _finish(discard=bool(_object(body).get("discard")))}


def note(body):
    """{"spool": id, "note", "tags"} for one spool, or {"note"} for the whole session."""
    body = _object(body)
    text = _text(body.get("note", ""), MAX_NOTE, "A note")
    tags = body.get("tags", [])
    if not isinstance(tags, list) or any(t not in TAGS for t in tags):
        raise ValueError("Unknown tag")
    with _lock:
        data = load()
        spool_id = body.get("spool")
        if spool_id is None:
            data["general_note"] = text
        else:
            if not any(s["id"] == spool_id for s in spools(data)):
                raise ValueError("Pick a spool from the list")
            kept = data["spools"].setdefault(spool_id, {})
            kept.update(note=text, tags=list(dict.fromkeys(tags)), updated_at=time.time())
        _save(data)
        return {"saved_at": data["saved_at"]}


def _spool_fields(body):
    fields = {
        name: _text(body.get(name, ""), 60, name.capitalize())
        for name in ("brand", "material", "name")
    }
    if not all(fields.values()):
        raise ValueError("A spool needs a brand, a material and a colour name")
    hex_colour = body.get("hex")
    if not isinstance(hex_colour, str) or len(hex_colour) != 7 or hex_colour[0] != "#" \
            or any(c not in "0123456789abcdefABCDEF" for c in hex_colour[1:]):
        raise ValueError("Pick the colour from the swatch (#rrggbb)")
    return dict(fields, hex=hex_colour.lower())


def spool(body):
    """Correct a spool ({"spool": id, brand, material, name, hex} or {"spool": id, "reset": true}), add one
    ({"add": true, ...}) or take an added one away ({"remove": id})."""
    body = _object(body)
    with _lock:
        data = load()
        if body.get("remove"):
            row = next((r for r in data["custom"] if r["id"] == body["remove"]), None)
            if not row:
                raise ValueError("Only a spool you added can be removed")
            row["removed"] = True
            spool_id = row["id"]
        elif body.get("add"):
            if len(data["custom"]) >= 100:
                raise ValueError("A hundred added spools is the limit")
            spool_id = _new_id(data, "C")
            data["custom"].append(
                dict(_spool_fields(body),
                     id=spool_id,
                     stack="extra",
                     level=len(data["custom"]) + 1,
                     shot=100 + len(data["custom"]),
                     source="yours",
                     name_from="you",
                     td=None,
                     finish="standard",
                     see_through=False,
                     note=""))
        else:
            spool_id = body.get("spool")
            if not any(s["id"] == spool_id for s in spools(data)):
                raise ValueError("Pick a spool from the list")
            kept = data["spools"].setdefault(spool_id, {})
            if body.get("reset"):
                kept.pop("edit", None)
            else:
                kept["edit"] = dict(_spool_fields(body), source="yours", name_from="you")
        _save(data)
        return {"spool": spool_id, "saved_at": data["saved_at"]}


def delete(body):
    """Hide a measurement or a reference ({"measurement": id} or {"reference": id}); "restore": true brings it back."""
    body = _object(body)
    restore = bool(body.get("restore"))
    with _lock:
        data = load()
        if body.get("reference"):
            rows, key = data["references"], body["reference"]
        else:
            rows, key = data["measurements"], body.get("measurement")
        row = next((r for r in rows if r["id"] == key), None)
        if row is None:
            raise ValueError("That is not in the bench file")
        row["deleted"] = not restore
        if restore:
            row.pop("deleted_at", None)
        else:
            row["deleted_at"] = time.time()
        _save(data)
        return {"id": key, "deleted": row["deleted"], "saved_at": data["saved_at"]}


def restore_last(body):
    """Bring back the measurement of one spool that was removed last."""
    spool_id = _object(body).get("spool")
    with _lock:
        hidden = [m for m in load()["measurements"] if m["spool"] == spool_id and m.get("deleted")]
    if not hidden:
        raise ValueError("Nothing removed from this spool to bring back")
    newest = max(hidden, key=lambda m: m.get("deleted_at", 0))
    return delete({"measurement": newest["id"], "restore": True})


def usb_reading(body):
    """A reading the bench page got down the cable."""
    return {"used": observe(body, "usb")}


def command(body):
    """Ask the Wi-Fi sensor to set or find its brightness. (Over USB the page sends commands down the cable itself.)"""
    body = _object(body)
    with _lock:
        printer_id, identity = _live.get("printer_id"), _live.get("identity")
    head = _head_of(printer_id, identity)
    if head is None:
        raise ValueError(
            "No Wi-Fi colour checker is ready to take a command. Wait for its next reading, or "
            "connect it by USB.")
    with mock_moonraker.use_printer(printer_id):
        return companion_sensor.queue_command(dict(body, toolhead=head))


POSTS = {
    "measure": start, "stop": stop, "reading": usb_reading, "note": note, "spool": spool,
    "delete": delete, "restore": restore_last, "command": command
}
