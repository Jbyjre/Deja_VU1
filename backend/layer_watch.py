"""
The first-layer check on a printer: setting up the camera once with four printed shapes, taking pictures after the
first layer, judging them against the print's own file, keeping the results, and (only if asked) pausing a print
whose first layer looks wrong. The judging is in layer_check.py; practice printers get a drawn picture
(layer_picture.py), labelled as one.
"""

import os
import re
import threading
import time

import console
import file_library
import jpeg_reader
import layer_check
import layer_picture
import logbook
import mock_moonraker
import modules
import sample_files
import storage

_DATA_DIR = storage.DATA_DIR
MODULE = "layer_check"
SETUP_NAME = "Deja Vu1 camera setup.stl"
KEPT = 20
FRAMES = 3
FRAME_GAP_S = 2.0
# check once the first layer is done, while the bed is still at the top
AUTO_LAYERS = (2, 4)
# past this the bed has moved down too far for the setup to still fit
LAST_LAYER = 10
# in all, how long to wait for the print head to leave the part (a tool change does it)
WAIT_CLEAR_S = 20.0
# nozzle height above which the bed has moved from where the setup fits (a pause lifts it)
BED_AWAY_MM = 4.0
KINDS = ("last", "setup")
HEAD_BYTES, TAIL_BYTES = 64 * 1024, 256 * 1024
_COLOUR_LINE = re.compile(r"^;\s*(?:filament_colou?r|extruder_colou?r)\s*=\s*(#[0-9A-Fa-f;#\s]+)$",
                          re.M)

_lock = threading.Lock()
_running = set()                # printers being checked right now
# printer -> (file, layer, settled): settled False looks again after a later layer
_done = {}


def _path(printer_id):
    return os.path.join(_DATA_DIR, f"layer_check.{printer_id}.json")


def _folder():
    return os.path.join(_DATA_DIR, "layer_pictures")


def _picture(printer_id, kind):
    for ext, mime in ((".jpg", "image/jpeg"), (".png", "image/png")):
        path = os.path.join(_folder(), f"{printer_id}-{kind}{ext}")
        if os.path.isfile(path):
            return path, mime
    return None, None


def load(printer_id):
    data = storage.load_json(_path(printer_id), {})
    data = data if isinstance(data, dict) else {}
    data.setdefault("auto", True)
    data.setdefault("pause", False)
    data.setdefault("results", [])
    return data


def _save(printer_id, data):
    storage.save_json(_path(printer_id), data)


def _update(printer_id, change):
    with _lock:
        data = load(printer_id)
        change(data)
        _save(printer_id, data)
        return data


def _keep_picture(printer_id, kind, raw, ext):
    os.makedirs(_folder(), exist_ok=True)
    for other in (".jpg", ".png"):
        old = os.path.join(_folder(), f"{printer_id}-{kind}{other}")
        if other != ext and os.path.isfile(old):
            os.remove(old)
    target = os.path.join(_folder(), f"{printer_id}-{kind}{ext}")
    part = target + ".part"
    with open(part, "wb") as handle:
        handle.write(raw)
    os.replace(part, target)


def _may_show(printer_id):
    """A real camera's kept pictures are shown only while the camera bridge is on; a drawn one always."""
    return not mock_moonraker.is_real(printer_id) or modules.is_enabled("camera")


def picture(printer_id, kind):
    """(bytes, content type) of the last checked or the setup picture, or None."""
    if kind not in KINDS or not _may_show(printer_id):
        return None
    path, mime = _picture(printer_id, kind)
    if not path:
        return None
    with open(path, "rb") as handle:
        return handle.read(), mime


# ---------------------------------------------------------------------------
# The print's own file, colours and heads
# ---------------------------------------------------------------------------

def _split_lines(chunks):
    tail = b""
    for chunk in chunks:
        parts = (tail + chunk).split(b"\n")
        tail = parts.pop()
        for part in parts:
            yield part.decode("utf-8", "replace")
    if tail:
        yield tail.decode("utf-8", "replace")


def first_layer(printer_id, name):
    """`layer_check.read_first_layer` of the file a printer holds (its own copy first, then the library's)."""
    if mock_moonraker.is_real(printer_id):
        try:
            with mock_moonraker.stream_gcode(name) as (status, _headers, chunks):
                if status >= 400:
                    raise ValueError(f"the printer answered {status}")
                return layer_check.read_first_layer(_split_lines(chunks))
        except (mock_moonraker.PrinterCommandError, OSError, ValueError) as exc:
            reason = str(exc)
    else:
        reason = "it is not in the library"
    try:
        with open(file_library._path(name), "r", encoding="utf-8", errors="replace") as handle:
            return layer_check.read_first_layer(handle)
    except (OSError, ValueError, LookupError):
        pass
    if ((name in sample_files.SAMPLES or name in sample_files.LEGACY)
            and name.lower().endswith(".gcode")):
        return layer_check.read_first_layer(sample_files.build(name).decode("utf-8").splitlines())
    return {"reason": f"The file of this print could not be read: {reason}"}


def _heads(state):
    """{file tool name: physical head name}: the printer's head map can send a colour to another head."""
    table = state.get("head_map_table") or []
    return {f"T{n}": f"T{table[n]}" if n < len(table) else f"T{n}" for n in range(4)}


def _colours(file):
    """{"T0": "#rrggbb"}: what the file asks each head for, from the printer's reading of the file, else the library's copy."""
    needed = mock_moonraker.get_current_job_requirements() or {}
    found = _file_colours(file)
    if needed.get("filename") in (None, file):
        for row in needed.get("required_filament") or []:
            if layer_check.parse_hex(row.get("expected_color_hex")):
                found[row.get("toolhead")] = row["expected_color_hex"]
    return found


def _file_colours(name):
    """The colour list the slicer writes into the file itself (near its start or its end), from the library's copy."""
    try:
        path = file_library._path(name)
        with open(path, "rb") as handle:
            start = handle.read(HEAD_BYTES)
            handle.seek(max(0, os.path.getsize(path) - TAIL_BYTES))
            end = handle.read()
    except (OSError, ValueError, LookupError):
        return {}
    for match in _COLOUR_LINE.finditer((start + b"\n" + end).decode("utf-8", "replace")):
        colours = [c.strip() for c in match.group(1).split(";")]
        return {f"T{n}": c for n, c in enumerate(colours[:4]) if layer_check.parse_hex(c)}
    return {}


# ---------------------------------------------------------------------------
# Pictures
# ---------------------------------------------------------------------------

def _decode(raw):
    picture_ = jpeg_reader.decode(raw, scale=2)
    return jpeg_reader.decode(raw, scale=1) if picture_.full[0] < 1000 else picture_


def _head_at(printer_id):
    """Where the nozzle is (x, y, z), in the file's millimetres, or None when the printer does not say."""
    live = (_state(printer_id).get("sync") or {}).get("live")
    return (live[0], live[1], live[2]) if live else None


def _over(at, areas):
    """Whether the print head, with its nozzle at `at`, is over one of the printed `areas` (x0, y0, x1, y1 in bed mm)."""
    near = layer_check.HEAD_HIDES_MM ** 2
    return any(
        max(x0 - at[0], 0.0, at[0] - x1)**2 + max(y0 - at[1], 0.0, at[1] - y1)**2 < near
        for x0, y0, x1, y1 in areas)


def _box(spots):
    xs, ys = [i for i, _ in spots], [j for _, j in spots]
    return (min(xs), min(ys), max(xs), max(ys))


def _capture(count, gap, sleep, where=None, areas=()):
    """
    `count` camera pictures `gap` seconds apart, as (decoded, as sent, nozzle places) rows. A picture that cannot be read
    (torn while the camera was writing it, or a placeholder while it starts) is skipped, with two extra tries; two good
    ones are enough. `where` tells where the nozzle is. Each picture waits, up to WAIT_CLEAR_S over all of them, while the
    head is over one of the printed `areas` or lifted well above the print; a picture still taken with it lifted is not
    used, as the bed is not where the setup fits. The places noted before and after a picture go with it.
    """
    good, problem, waited = [], None, 0.0
    for k in range(count + 2):
        if k:
            sleep(gap)
        at = where() if where else None
        while at and waited < WAIT_CLEAR_S and (at[2] > BED_AWAY_MM or _over(at, areas)):
            sleep(0.25)
            waited += 0.25
            at = where()
        if at and at[2] > BED_AWAY_MM:
            problem = ValueError(
                "The print head is lifted well above the print (a pause does that), so the picture "
                "would not line up. Check while the first layers print")
            continue
        try:
            data, mime = mock_moonraker.camera_snapshot()
            if mime != "image/jpeg":
                raise ValueError("The camera did not send a JPEG picture")
            after = where() if where else None
            good.append((_decode(data), data, [p[:2] for p in (at, after) if p]))
        except ValueError as exc:
            problem = exc
            continue
        if len(good) == count:
            break
    if len(good) < 2:
        raise problem or ValueError("The camera gave no picture")
    return good


# ---------------------------------------------------------------------------
# What the card shows
# ---------------------------------------------------------------------------

def _state(printer_id):
    with mock_moonraker.use_printer(printer_id):
        return mock_moonraker.get_printer_state()


def _layer(state):
    value = (state.get("layer") or {}).get("current")
    return value if isinstance(value, int) else None


def _why_not(printer_id, state, data):
    """Why a check cannot run now, in words; None when it can."""
    if state.get("state") not in ("printing", "paused") or not state.get("current_file"):
        return "Start a print: the check looks at its first layer."
    if not mock_moonraker.is_real(printer_id):
        return None                          # a drawn picture can show the first layer at any time
    if not modules.is_enabled("camera"):
        return "Switch on the camera bridge in Settings, so Deja Vu1 can see the bed."
    if not data.get("camera"):
        return "Set up the camera once first."
    layer = _layer(state)
    if layer is not None and layer < 2:
        return "The first layer is still printing. The check runs when it is done."
    if layer is not None and layer > LAST_LAYER:
        return "The first layer is covered by now. The check works in the first few layers."
    return None


def status(printer_id):
    """What the card shows. Reads only."""
    real = mock_moonraker.is_real(printer_id)
    data = load(printer_id)
    state = _state(printer_id)
    reason = _why_not(printer_id, state, data)
    camera = data.get("camera") or {}
    results = data["results"]
    setup = data.get("setup") or {}
    shown = _may_show(printer_id)
    return {
        "printer": printer_id, "practice": not real, "calibrated": not real or bool(camera),
        "printing": state.get("state") in ("printing", "paused"), "file": state.get("current_file"),
        "layer": _layer(state), "can_check": reason is None, "reason": reason,
        "checking": printer_id in _running, "auto": bool(data["auto"]), "pause": bool(
            data["pause"]), "setup_picture": shown and _picture(printer_id, "setup")[0] is not None,
        "setup_file": setup.get("file"), "setup_at": setup.get("at"),
        "setup_size": setup.get("size"), "points": camera.get("points"),
        "last": results[0] if results else None, "history": results[1:8], "dots": data.get("dots")
        or [], "picture": shown and _picture(printer_id, "last")[0] is not None
    }


# ---------------------------------------------------------------------------
# Setting up and checking
# ---------------------------------------------------------------------------

def take_setup_picture(printer_id, sleep=time.sleep):
    """While the setup shapes print: find them in the file and keep a picture to point at."""
    if not mock_moonraker.is_real(printer_id):
        raise ValueError("A practice printer needs no camera setup")
    state = _state(printer_id)
    name = state.get("current_file")
    layer = _layer(state)
    if state.get("state") not in ("printing", "paused") or not name:
        raise ValueError("Print the setup shapes first, then take the picture while they print")
    if layer is not None and not 1 < layer <= LAST_LAYER:
        raise ValueError(
            "Take the picture once the first layer is done, within the first few layers")
    if not modules.is_enabled("camera"):
        raise ValueError("Switch on the camera bridge in Settings first")
    with mock_moonraker.use_printer(printer_id):
        first = first_layer(printer_id, name)
        if first.get("reason"):
            raise ValueError(first["reason"])
        bed = layer_check.setup_points(first)
        if bed is None:
            raise ValueError(
                "This print is not the setup shapes. Print the file Deja Vu1 added to Files")
        shapes = [(x - 15, y - 15, x + 15, y + 15) for x, y in bed]
        pairs = _capture(2, FRAME_GAP_S, sleep, lambda: _head_at(printer_id), shapes)
        # the newest: the first can be an old one
        picture, data, _at = pairs[-1]
    size = list(picture.full)
    _keep_picture(printer_id, "setup", data, ".jpg")
    _update(printer_id,
            lambda d: d.update(setup={"file": name, "at": time.time(), "bed": bed, "size": size}))


def set_corners(printer_id, points):
    """The four shapes as the person picked them in the setup picture (fractions of the picture)."""
    setup = load(printer_id).get("setup") or {}
    if not setup.get("bed"):
        raise ValueError("Take the setup picture first")
    try:
        picked = [(float(u), float(v)) for u, v in points]
    except (TypeError, ValueError):
        raise ValueError("Pick all four shapes") from None
    problem = layer_check.corner_problem(setup["bed"], picked)
    if problem:
        raise ValueError(problem)
    _update(printer_id,
            lambda d: d.update(camera={"points": picked, "bed": setup["bed"], "at": time.time()}))


def forget_setup(printer_id):
    _update(printer_id, lambda d: (d.pop("camera", None), d.pop("setup", None)))
    path, _mime = _picture(printer_id, "setup")
    if path:
        os.remove(path)


def set_options(printer_id, auto=None, pause=None):
    def change(data):
        if auto is not None:
            data["auto"] = auto is True
        if pause is not None:
            data["pause"] = pause is True
    _update(printer_id, change)


def run(printer_id, auto=False, fault=None, sleep=time.sleep, publish=None):
    """One check of the current print's first layer. Returns the result it kept."""
    with _lock:
        if printer_id in _running:
            raise ValueError("A check is already running")
        _running.add(printer_id)
    try:
        return _run(printer_id, auto, fault, sleep, publish)
    finally:
        with _lock:
            _running.discard(printer_id)


def _run(printer_id, auto, fault, sleep, publish):
    real = mock_moonraker.is_real(printer_id)
    data = load(printer_id)
    state = _state(printer_id)
    reason = _why_not(printer_id, state, data)
    if reason:
        raise ValueError(reason)
    name = state["current_file"]
    with mock_moonraker.use_printer(printer_id):
        first = first_layer(printer_id, name)
        if first.get("reason"):
            raise ValueError(first["reason"])
        colours = _colours(name)
        heads_at = None
        if real:
            areas = [_box(spots) for spots in (first["parts"] or first["cells"]).values() if spots]
            pairs = _capture(FRAMES, FRAME_GAP_S, sleep, lambda: _head_at(printer_id), areas)
            frames, shown = [frame for frame, _raw, _at in pairs], pairs[len(pairs) // 2][1]
            heads_at = [at for _frame, _raw, at in pairs]
            camera = data["camera"]
            h = layer_check.homography(camera["bed"], camera["points"])
            ext = ".jpg"
        else:
            drawn = layer_picture.draw(first,
                                       colours,
                                       fault=fault if fault in layer_picture.FAULTS else None,
                                       width=960,
                                       height=540)
            frames, shown, h, ext = [drawn], drawn.png(), layer_picture.camera(), ".png"
        found = layer_check.judge(frames, first, h, colours, heads_at)
    heads = _heads(state)
    for row in found["heads"]:
        row["head"] = heads.get(row["tool"], row["tool"])
        other = row.get("with")
        row["words"] = layer_check.say(row["head"],
                                       heads.get(other, other) if other else None,
                                       row["verdict"],
                                       coloured=bool(row["expected"]))
    result = {
        "at": time.time(), "file": name, "layer": _layer(state), "verdict": found["verdict"],
        "headline": layer_check.headline(found["verdict"], found["heads"]), "heads": found["heads"],
        "auto": bool(auto), "practice": not real, "paused": False, "pause_problem": None,
        "size": [frames[0].width, frames[0].height]
    }
    if result["verdict"] == "look" and real:
        if data["pause"] and auto:
            _pause(printer_id, name, result)
        _log_problem(printer_id, result)
    _keep_picture(printer_id, "last", shown, ext)
    _update(printer_id,
            lambda d: d.update(results=([result] + d["results"])[:KEPT], dots=found["dots"]))
    if publish and result["verdict"] == "look":
        publish({
            "type": "layer_check", "printer": printer_id,
            "printer_name": mock_moonraker.printer_name(printer_id), "verdict": result["verdict"],
            "headline": result["headline"], "paused": result["paused"], "demo": not real
        })
    return result


def _pause(printer_id, name, result):
    state = _state(printer_id)
    if state.get("state") != "printing" or state.get("current_file") != name:
        return
    try:
        with mock_moonraker.use_printer(printer_id):
            mock_moonraker.pause_print()
        result["paused"] = True
    except Exception as exc:                  # noqa: BLE001 - a refused pause is said, never raised over the result
        result["pause_problem"] = str(exc)[:200]


def _log_problem(printer_id, result):
    words = " ".join([result["headline"]] + [row["words"] for row in result["heads"]
                                              if row["verdict"] in layer_check.BAD])
    try:
        logbook.add(
            words[: logbook.MAX_TEXT], tags=["first layer"], printer_id=printer_id, auto=True
        )
    except (ValueError, OSError) as exc:
        console.write(f"  first-layer check: the logbook entry was not saved ({exc})\n")


def add_setup_model():
    """The setup shapes as a model in Files, ready to slice and print. A second press finds the same one."""
    model = layer_check.setup_stl()
    if file_library.exists(SETUP_NAME) and file_library.read_bytes(SETUP_NAME) == model:
        return file_library.clean_name(SETUP_NAME)
    name = file_library.free_name(SETUP_NAME)
    return file_library.save(name, model, origin="layer_check")["name"]


# ---------------------------------------------------------------------------
# By itself, after the first layer
# ---------------------------------------------------------------------------

def watch(printer_id, state, publish=None):
    """Called with every reading of a real printer: once a print, after its first layer, look."""
    if state.get("state") not in ("printing", "paused"):
        _done.pop(printer_id, None)
        return None
    name, layer = state.get("current_file"), _layer(state)
    if state.get("state") != "printing" or not name or layer is None:
        return None
    tried = _done.get(printer_id)
    if (not AUTO_LAYERS[0] <= layer <= AUTO_LAYERS[1]
            or (tried and tried[0] == name and (tried[2] or layer <= tried[1]))):
        return None
    _done[printer_id] = (name, layer, True)
    if not modules.is_enabled(MODULE) or not modules.is_enabled("camera"):
        return None
    data = load(printer_id)
    is_setup = "camera setup" in name.lower().replace("_", " ").replace("-", " ")
    if not (is_setup or (data["auto"] and data.get("camera"))):
        return None
    worker = threading.Thread(target=_watched,
                              args=(printer_id, is_setup, publish, (name, layer)),
                              daemon=True,
                              name=f"first-layer-{printer_id}")
    worker.start()
    return worker


def _watched(printer_id, is_setup, publish, tried):
    try:
        if is_setup:
            take_setup_picture(printer_id)
        else:
            result = run(printer_id, auto=True, publish=publish)
            if (result["verdict"] == "cannot_tell"
                    and any(row["verdict"] == "hidden" for row in result["heads"])):
                # something was in the way: look again next layer
                _done[printer_id] = (tried[0], tried[1], False)
    except Exception as exc:                  # noqa: BLE001 - a background look never takes anything down
        console.write(f"  first-layer check on {printer_id}: {exc}\n")


def forget_printer(printer_id):
    _done.pop(printer_id, None)
    for kind in KINDS:
        path, _mime = _picture(printer_id, kind)
        if path:
            os.remove(path)
    for path in (_path(printer_id), storage.prev_path(_path(printer_id))):
        if os.path.exists(path):
            os.remove(path)


def reset():
    """For tests."""
    with _lock:
        _running.clear()
        _done.clear()
