"""
calibration.py
==============

Calibration prints for the Slicer: a tuning tower made here, the printer's own `TUNING_TOWER` command added to the sliced file, and the
person's reading of the printed tower turned into a number they can keep.

How a test works (Klipper's documented way, `docs/G-Codes.md` "TUNING_TOWER", `docs/Pressure_Advance.md`, `docs/Resonance_Compensation.md`):
the printer runs `TUNING_TOWER COMMAND=<command> PARAMETER=<name> START=<value> ...` once before the first layer and then changes one value
with the height of the print. The tower's bands show where each value took over. Nothing here guesses a number for a printer: the start
value of a temperature or flow test comes from the head's own filament, the rest come from Klipper's documentation and are shown in the
panel before anything is printed.

Pure functions: no file or network access. The slice job calls `apply_to_gcode`; the Slicer's panel calls `plan`, `model_stl` and `result`.
Nothing here writes to a printer: the tuning command travels inside the sliced file like any other line of G-code, and the printer's own
list of commands (`gcode/help`) decides whether the panel warns that a command may be missing.
"""

import math
import re
import struct

MAX_PARAM_CHARS = 40


def _spec(key, label, unit, default, lo, hi, kind="float", help_text=""):
    return {
        "key": key, "label": label, "unit": unit, "default": default, "min": lo, "max": hi,
        "kind": kind, "help": help_text
    }


# Every test: what it is for, the printer commands it needs, the values it asks for, what the slice should look like, and what it saves.
# `needs` names only commands Klipper registers with a help text, because that is all `gcode/help` lists: M104 and M221 are standard
# G-code every Klipper printer has, and they never appear in that list (checked in Klipper's gcode.py, gcode_move.py), so asking the
# list for them would warn about a command that is there.
TESTS = {
    "temperature": {
        "title": "Temperature tower",
        "what": "Find the nozzle temperature where this filament looks best: each band of the tower "
                "prints at its own temperature.",
        "needs": ["TUNING_TOWER"],
        "model": "bands",
        "saves": "nozzle_temperature",
        "params": [
            _spec(
                "start",
                "Top temperature",
                "°C",
                None,
                170,
                320,
                "int",
                "The first band, at the bottom, prints at this temperature.",
            ),
            _spec(
                "step", "Step per band", "°C", 5, 1, 20, "int", "Each band up is this much cooler."
            ),
            _spec("bands", "Bands", "", 7, 3, 12, "int"),
            _spec("band_height", "Band height", "mm", 8, 4, 15, "float"),
        ],
        "look_for": "The band with the cleanest surface, the least stringing and bridges that hold. "
                    "Pick its temperature below.",
    },
    "flow": {
        "title": "Flow tower",
        "what": "Find how much plastic this filament needs: each band prints at its own extrusion "
        "percentage (Klipper's M221).",
        "needs": ["TUNING_TOWER"],
        "model": "bands",
        "saves": "filament_flow_ratio",
        "params": [
            _spec(
                "start",
                "First band",
                "%",
                106,
                50,
                150,
                "int",
                "The bottom band prints at this extrusion percentage.",
            ),
            _spec(
                "step", "Step per band", "%", 2, 1, 10, "int", "Each band up is this much lower."
            ),
            _spec("bands", "Bands", "", 7, 3, 12, "int"),
            _spec("band_height", "Band height", "mm", 8, 4, 15, "float"),
        ],
        "look_for": "The band whose walls are smooth with no gaps between lines and no ridges. Pick "
                    "its percentage below.",
    },
    "pressure_advance": {
        "title": "Pressure advance",
        "what": "Find the pressure advance that keeps corners sharp: the value rises with the "
        "height of the tower.",
        "needs": ["TUNING_TOWER", "SET_PRESSURE_ADVANCE", "SET_VELOCITY_LIMIT"],
        "model": "tube",
        "saves": "pressure_advance",
        "params": [
            _spec(
                "start",
                "Start value",
                "",
                0,
                0,
                1,
                "float",
                "The value at the bottom of the tower.",
            ),
            _spec(
                "factor",
                "Rise per mm",
                "",
                0.005,
                0.0005,
                0.05,
                "float",
                "Klipper's documented value for a direct-drive extruder is 0.005.",
            ),
            _spec("height", "Tower height", "mm", 40, 10, 100, "float"),
        ],
        "look_for": "Measure the height where the corners look best with calipers. When in doubt, "
        "take the lower height.",
    },
    "ringing": {
        "title": "Ringing (wall banding)",
        "what": "Measure the ripples after sharp corners: acceleration rises every 5 mm, and the "
        "distance between ripples gives the printer's ringing frequency.",
        "needs": ["TUNING_TOWER", "SET_VELOCITY_LIMIT", "SET_PRESSURE_ADVANCE"],
        "model": "ringing",
        "saves": None,
        "params": [
            _spec("start", "Start acceleration", "mm/s²", 1500, 500, 20000, "int"),
            _spec("step", "Step per band", "mm/s²", 500, 100, 5000, "int"),
            _spec("height", "Tower height", "mm", 40, 10, 100, "float"),
        ],
        "look_for": "On the side with one dot (X axis) or two dots (Y axis), mark several ripples, "
        "measure their distance, and count them.",
    },
    "retraction": {
        "title": "Retraction tower",
        "what": "Find how much to retract so travel moves leave no strings: the retraction length "
        "rises with the height of the tower.",
        "needs": ["TUNING_TOWER", "SET_RETRACTION"],
        "model": "pillars",
        "saves": "filament_retraction_length",
        "params": [
            _spec("start", "Start length", "mm", 0, 0, 5, "float"),
            _spec("factor", "Rise per mm", "mm", 0.05, 0.005, 0.5, "float"),
            _spec("height", "Tower height", "mm", 40, 10, 100, "float"),
        ],
        "look_for": "Measure the height above which the strings between the two pillars disappear. "
        "When in doubt, take the higher height.",
    },
}

ORDER = ("temperature", "flow", "pressure_advance", "retraction", "ringing")

# The marker the engine writes before every layer (the Preview reads layers from it too); the tuning lines go in front of the first one.
LAYER_MARK = ";LAYER_CHANGE"


def _number(value, spec):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{spec['label']} needs a number") from None
    if not math.isfinite(number) or not spec["min"] <= number <= spec["max"]:
        unit = f" {spec['unit']}" if spec["unit"] else ""
        raise ValueError(
            f"{spec['label']} must be between {spec['min']:g} and {spec['max']:g}{unit}")
    if spec["kind"] == "int":
        if number != int(number):
            raise ValueError(f"{spec['label']} must be a whole number")
        return int(number)
    return round(number, 4)


def test(test_id):
    if test_id not in TESTS:
        raise ValueError("That calibration test does not exist")
    return TESTS[test_id]


def normalise(test_id, params):
    """The test's values checked and completed from its defaults; a value with no default (the temperature) must be given."""
    spec = test(test_id)
    params = params if isinstance(params, dict) else {}
    out = {}
    for p in spec["params"]:
        raw = params.get(p["key"], p["default"])
        if raw is None or raw == "":
            raise ValueError(f"Give the {p['label'].lower()}")
        out[p["key"]] = _number(raw, p)
    if test_id in ("temperature", "flow"):
        last = out["start"] - out["step"] * (out["bands"] - 1)
        low = spec["params"][0]["min"]
        if last < low:
            raise ValueError(
                f"The last band would be {last:g}, below the lowest allowed value {low:g}: use "
                "fewer bands or a smaller step"
            )
    if test_id == "temperature":
        out["height"] = round(out["bands"] * out["band_height"], 4)
    if test_id == "flow":
        out["height"] = round(out["bands"] * out["band_height"], 4)
    return out


def bands(test_id, params):
    """The value of each band from the bottom: [{band, from, to, value}] (temperature and flow towers)."""
    p = normalise(test_id, params)
    return [{
        "band": i + 1, "from": round(i * p["band_height"], 4), "to": round(
            (i + 1) * p["band_height"], 4), "value": p["start"] - p["step"] * i
    } for i in range(p["bands"])]


def tower_command(test_id, params):
    """The one TUNING_TOWER line, exactly as Klipper documents each form."""
    p = normalise(test_id, params)
    if test_id == "temperature":
        return f"TUNING_TOWER COMMAND=M104 PARAMETER=S START={p['start']} STEP_DELTA={-p['step']} STEP_HEIGHT={p['band_height']:g}"
    if test_id == "flow":
        return f"TUNING_TOWER COMMAND=M221 PARAMETER=S START={p['start']} STEP_DELTA={-p['step']} STEP_HEIGHT={p['band_height']:g}"
    if test_id == "pressure_advance":
        return f"TUNING_TOWER COMMAND=SET_PRESSURE_ADVANCE PARAMETER=ADVANCE START={p['start']:g} FACTOR={p['factor']:g}"
    if test_id == "retraction":
        return f"TUNING_TOWER COMMAND=SET_RETRACTION PARAMETER=RETRACT_LENGTH START={p['start']:g} FACTOR={p['factor']:g}"
    return f"TUNING_TOWER COMMAND=SET_VELOCITY_LIMIT PARAMETER=ACCEL START={p['start']} STEP_DELTA={p['step']} STEP_HEIGHT=5"


def lines(test_id, params):
    """Lines to add before the first layer: `required` always, `optional` only when the printer lists the command (an unknown
    command stops a print, so a command nobody has confirmed is left out and the panel says so)."""
    p = normalise(test_id, params)
    required, optional = [], []
    if test_id == "pressure_advance":
        required.append("SET_VELOCITY_LIMIT SQUARE_CORNER_VELOCITY=1 ACCEL=500")
    if test_id == "ringing":
        required.append("SET_PRESSURE_ADVANCE ADVANCE=0")
        optional.append(("SET_INPUT_SHAPER", "SET_INPUT_SHAPER SHAPER_FREQ_X=0 SHAPER_FREQ_Y=0"))
        optional.append(("SET_VELOCITY_LIMIT", "SET_VELOCITY_LIMIT MINIMUM_CRUISE_RATIO=0"))
    required.append(tower_command(test_id, p))
    return {"required": required, "optional": optional}


def slice_hints(test_id, params, nozzle=0.4):
    """What the slice should look like for this test, as settings the Slicer already knows: `process` (process settings), `filament`
    (per-head numbers), `machine` (printer settings allowed through the working profile) and `advice` (things only the person can check)."""
    p = normalise(test_id, params)
    process, filament, machine, advice = {}, {}, {}, []
    if test_id == "temperature":
        filament = {
            "nozzle_temperature": p["start"], "nozzle_temperature_initial_layer": p["start"]
        }
        advice.append(
            "The first layer and the rest are set to the top temperature, so the engine adds no "
            "temperature change of its own."
        )
    elif test_id == "flow":
        advice.append(
            "The engine's own flow ratio stays as it is; the tower multiplies it band by band.")
    elif test_id == "pressure_advance":
        layer = round(0.75 * nozzle, 2)
        process = {
            "outer_wall_speed": 100, "inner_wall_speed": 100, "sparse_infill_density": 0,
            "layer_height": layer
        }
        filament = {"pressure_advance": 0}
        advice.append(
            "Klipper's guide: about 100 mm/s, no infill, a layer height near 75% of the nozzle. "
            "Switch off dynamic acceleration control and scarf seams if your profile has them.")
    elif test_id == "ringing":
        process = {
            "outer_wall_speed": 90, "inner_wall_speed": 90, "sparse_infill_density": 0,
            "top_shell_layers": 0, "wall_loops": 1, "layer_height": 0.2
        }
        filament = {"slow_down_layer_time": 2, "pressure_advance": 0}
        advice.append(
            "Klipper's guide: 0.2 mm layers, one or two walls, no infill or top layers, 80 to 100 "
            "mm/s on outer walls, minimum layer time at most 3 s, dynamic acceleration control off. "
            "Do not turn the model.")
    elif test_id == "retraction":
        machine = {"use_firmware_retraction": True}
        advice.append(
            "The file asks the printer to retract (G10 and G11), so the printer must have firmware "
            "retraction set up."
        )
    return {"process": process, "filament": filament, "machine": machine, "advice": advice}


def check_commands(test_id, known):
    """Which of the test's commands the printer lists. `known` is a set of command names, or None when the printer was not asked or did
    not answer: then nothing is claimed ('unknown')."""
    needs = test(test_id)["needs"]
    if known is None:
        return {"state": "unknown", "needs": needs, "missing": []}
    have = {str(k).upper() for k in known}
    missing = [n for n in needs if n.upper() not in have]
    return {"state": "missing" if missing else "ok", "needs": needs, "missing": missing}


def plan(test_id, params, nozzle=0.4, known=None):
    """Everything the panel shows before printing."""
    p = normalise(test_id, params)
    spec = test(test_id)
    out = {
        "test": test_id, "title": spec["title"], "params": p, "command": tower_command(test_id, p),
        "lines": lines(test_id, p), "slice": slice_hints(test_id, p, nozzle),
        "printer": check_commands(test_id, known), "look_for": spec["look_for"]
    }
    if spec["model"] == "bands":
        out["bands"] = bands(test_id, p)
    else:
        out["top"] = _top_value(test_id, p)
    out["height"] = p["height"]
    out["model_name"] = model_name(test_id, p)
    return out


def _top_value(test_id, p):
    if test_id == "pressure_advance" or test_id == "retraction":
        return round(p["start"] + p["factor"] * p["height"], 5)
    if test_id == "ringing":
        return p["start"] + p["step"] * (math.ceil(p["height"] / 5) - 1)
    return None


def model_name(test_id, params):
    p = normalise(test_id, params)
    tag = "-".join(f"{p[k]:g}" for k in sorted(p) if k != "height")
    return f"calibration-{test_id.replace('_', '-')}-{tag}.stl"


# ---------------------------------------------------------------------------------------------------------------------------------------
# Results: the number the person reads off the printed tower
# ---------------------------------------------------------------------------------------------------------------------------------------
def result(test_id, params, reading, current=None):
    """
    `reading` is what the person measured: a `band` (temperature, flow), a `height` in mm (pressure advance, retraction) or
    `speed`, `distance` and `waves` (ringing). `current` is the head's present value of the setting this test saves, when known.
    Returns {value, key, text, save} where `save` is the setting to keep (or None).
    """
    p = normalise(test_id, params)
    reading = reading if isinstance(reading, dict) else {}

    def get(name, label, lo, hi):
        try:
            value = float(reading.get(name))
        except (TypeError, ValueError):
            raise ValueError(f"Give the {label}") from None
        if not math.isfinite(value) or not lo <= value <= hi:
            raise ValueError(f"The {label} must be between {lo:g} and {hi:g}")
        return value

    if test_id in ("temperature", "flow"):
        band = int(get("band", "band number", 1, p["bands"]))
        value = p["start"] - p["step"] * (band - 1)
        if test_id == "temperature":
            return {
                "value": value, "key": "nozzle_temperature", "save": {"nozzle_temperature": value},
                "text": f"Band {band} printed at {value} °C. Use {value} °C for this filament."
            }
        if current is None:
            raise ValueError("The head's present flow ratio is needed to work out the new one")
        try:
            now = float(current)
        except (TypeError, ValueError):
            raise ValueError(
                "The head's present flow ratio is needed to work out the new one") from None
        new = round(now * value / 100.0, 4)
        return {
            "value": new, "key": "filament_flow_ratio", "save": {"filament_flow_ratio": new},
            "text": f"Band {band} printed at {value}%. New flow ratio: {now:g} × {value}% = "
                    f"{new:g}."
        }
    if test_id == "pressure_advance":
        height = get("height", "height", 0, p["height"])
        value = round(p["start"] + height * p["factor"], 4)
        return {
            "value": value, "key": "pressure_advance", "save": {"pressure_advance": value},
            "text": f"{p['start']:g} + {height:g} mm × {p['factor']:g} = {value:g}. Klipper's "
                    "guide: when in doubt, prefer a lower height."
        }
    if test_id == "retraction":
        height = get("height", "height", 0, p["height"])
        value = round(p["start"] + height * p["factor"], 3)
        return {
            "value": value, "key": "filament_retraction_length",
            "save": {"filament_retraction_length": value},
            "text": f"{p['start']:g} + {height:g} mm × {p['factor']:g} = {value:g} mm of "
                    "retraction."
        }
    # Ringing: frequency = speed × waves / distance (Klipper's Resonance Compensation guide). Nothing is saved: the printer's own
    # input shaper settings are not written by Deja Vu1.
    speed = get("speed", "outer wall speed", 5, 500)
    waves = get("waves", "number of ripples", 1, 100)
    distance = get("distance", "distance", 0.5, 400)
    freq = round(speed * waves / distance, 1)
    return {
        "value": freq, "key": None, "save": None,
        "text": f"{speed:g} mm/s × {waves:g} ripples ÷ {distance:g} mm = {freq:g} Hz. Measure the "
                "other side too; Deja Vu1 does not change the printer's input shaper."
    }


def spec_from(body):
    """The calibration part of a slice request, checked: {test, params, known}, or None when the slice is an ordinary one.
    `known` is the printer's command names as the browser read them from the printer, or None when it could not."""
    if not body:
        return None
    if not isinstance(body, dict):
        raise ValueError("The calibration request is not readable")
    test_id = body.get("test")
    params = normalise(test_id, body.get("params"))
    known = body.get("known")
    if known is not None:
        if not isinstance(known, list) or len(known) > 3000:
            raise ValueError("The printer's command list is not readable")
        known = sorted({str(k).upper() for k in known if re.match(r"^[A-Za-z0-9_]{1,64}$", str(k))})
    return {"test": test_id, "params": params, "known": known}


# ---------------------------------------------------------------------------------------------------------------------------------------
# Adding the tuning lines to a sliced file
# ---------------------------------------------------------------------------------------------------------------------------------------
def apply_to_gcode(text, test_id, params, known=None):
    """
    Return (new_text, report): the sliced file with the test's lines in front of its first layer. Raises ValueError (in words) when the
    file has no layer marker, so a calibration job never saves a file that would print without its tuning command.
    `known`: the printer's command names, or None. An optional line is added only when `known` lists its command.
    """
    p = normalise(test_id, params)
    spec = test(test_id)
    at = text.find(LAYER_MARK)
    if at < 0:
        raise ValueError(
            "The sliced file has no layer markers, so the tuning command cannot be placed before "
            "the first layer. Slice again; if it stays this way, copy the report to ask for help")
    # Only at the start of a line.
    while at > 0 and text[at - 1] != "\n":
        at = text.find(LAYER_MARK, at + 1)
        if at < 0:
            raise ValueError(
                "The sliced file has no layer markers, so the tuning command cannot be placed "
                "before the first layer"
            )
    nl = "\r\n" if "\r\n" in text[:at + 200] else "\n"
    block = lines(test_id, p)
    chosen, skipped = list(block["required"]), []
    have = None if known is None else {str(k).upper() for k in known}
    for command, line in block["optional"]:
        if have is not None and command.upper() in have:
            chosen.append(line)
        else:
            skipped.append({
                "command": command, "line": line,
                "why": "the printer did not say it has this command"
                if have is not None else "the printer's command list was not available"
            })
    head = [f"; ---- Deja Vu1 calibration: {spec['title']} ----"]
    head += [f"; {k}={p[k]:g}" for k in sorted(p)]
    tail = ["; ---- end of calibration lines ----"]
    insert = nl.join(head + chosen + tail) + nl
    return text[:at] + insert + text[at:], {
        "inserted": chosen, "skipped": skipped, "marker_offset": at
    }


# ---------------------------------------------------------------------------------------------------------------------------------------
# The tower models (own geometry: boxes, prisms and seven-segment digits; binary STL)
# ---------------------------------------------------------------------------------------------------------------------------------------
def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _solid(points, faces, tris):
    """Add a convex solid's faces to `tris`, turning each so it faces away from the solid's middle."""
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    cz = sum(p[2] for p in points) / len(points)
    for face in faces:
        for k in range(1, len(face) - 1):
            a, b, c = points[face[0]], points[face[k]], points[face[k + 1]]
            n = _cross((b[0] - a[0], b[1] - a[1], b[2] - a[2]),
                       (c[0] - a[0], c[1] - a[1], c[2] - a[2]))
            if n == (0, 0, 0):
                continue
            mid = ((a[0] + b[0] + c[0]) / 3 - cx, (a[1] + b[1] + c[1]) / 3 - cy,
                   (a[2] + b[2] + c[2]) / 3 - cz)
            if n[0] * mid[0] + n[1] * mid[1] + n[2] * mid[2] < 0:
                b, c = c, b
            tris.append((a, b, c))


def _box(tris, x0, y0, z0, x1, y1, z1):
    pts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1),
           (x1, y1, z1), (x0, y1, z1)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    _solid(pts, faces, tris)


def _wedge(tris, x0, x1, y0, y1, z0, z1, reach):
    """A triangle in the X-Z plane (the long edge against the block at x0, 45 degrees underneath) extruded along Y."""
    pts = [(x0, y0, z0), (x0, y0, z1), (x0 + reach, y0, z1), (x0, y1, z0), (x0, y1, z1),
           (x0 + reach, y1, z1)]
    faces = [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (0, 3, 5, 2)]
    _solid(pts, faces, tris)


# Seven-segment digits: a top, b upper right, c lower right, d bottom, e lower left, f upper left, g middle.
_DIGITS = {
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
    "7": "abc", "8": "abcdefg", "9": "abcdfg"
}


def _text(tris, text, cx, y_face, z_mid, size=5.0, stroke=0.9, raise_by=0.6):
    """Raised digits on a face that looks towards -Y, centred on x = cx. Only digits and one decimal point."""
    width = size * 0.6
    gap = stroke * 1.2
    total = 0.0
    for ch in text:
        total += (stroke + gap) if ch == "." else (width + gap)
    x = cx - (total - gap) / 2
    y0, y1 = y_face - raise_by, y_face + 0.2
    z_lo, z_hi = z_mid - size / 2, z_mid + size / 2
    for ch in text:
        if ch == ".":
            _box(tris, x, y0, z_lo, x + stroke, y1, z_lo + stroke)
            x += stroke + gap
            continue
        segs = _DIGITS.get(ch, "")
        zm = (z_lo + z_hi) / 2
        boxes = {
            "a": (x, z_hi - stroke, x + width, z_hi), "d": (x, z_lo, x + width, z_lo + stroke),
            "g": (x, zm - stroke / 2, x + width, zm + stroke / 2), "f": (x, zm, x + stroke, z_hi),
            "b": (x + width - stroke, zm, x + width, z_hi), "e": (x, z_lo, x + stroke, zm),
            "c": (x + width - stroke, z_lo, x + width, zm)
        }
        for s in segs:
            bx0, bz0, bx1, bz1 = boxes[s]
            _box(tris, bx0, y0, bz0, bx1, y1, bz1)
        x += width + gap


def _label(value):
    return f"{value:g}"


def _build_bands(test_id, p):
    tris = []
    block_w, block_d = 26.0, 14.0
    for item in bands(test_id, p):
        z0, z1 = item["from"], item["to"]
        _box(tris, -block_w / 2, -block_d / 2, z0, block_w / 2, block_d / 2, z1)
        # A thin pin to the left (stringing) and a 45 degree shelf to the right (overhang) on every band.
        _box(tris, -block_w / 2 - 10, -2, z0, -block_w / 2 - 6, 2, z1)
        _wedge(tris, block_w / 2, block_w / 2 + 5, -4, 4, z0 + (z1 - z0) * 0.4, z1, 5.0)
        _text(tris, _label(item["value"]), 0.0, -block_d / 2, (z0 + z1) / 2)
    return tris


def _tube(tris, outer_x, outer_y, wall, height):
    hx, hy = outer_x / 2, outer_y / 2
    _box(tris, -hx, -hy, 0, hx, -hy + wall, height)      # front
    _box(tris, -hx, hy - wall, 0, hx, hy, height)        # back
    _box(tris, -hx, -hy + wall, 0, -hx + wall, hy - wall, height)   # left
    _box(tris, hx - wall, -hy + wall, 0, hx, hy - wall, height)     # right


def _ticks(tris, x, y, height):
    """Small marks on the front left edge every 5 mm, a long one every 10 mm, to read heights by."""
    z = 5.0
    while z < height:
        long_mark = int(round(z)) % 10 == 0
        _box(tris, x - (6.0 if long_mark else 3.0), y - 0.6, z - 0.3, x, y + 0.3, z + 0.3)
        z += 5.0


def _build_tube(p):
    tris = []
    side, wall = 40.0, 1.2
    _tube(tris, side, side, wall, p["height"])
    _ticks(tris, -side / 2, -side / 2, p["height"])
    return tris


def _build_ringing(p):
    tris = []
    ox, oy, wall = 50.0, 30.0, 1.2
    height = p["height"]
    _tube(tris, ox, oy, wall, height)
    hx, hy = ox / 2, oy / 2
    rib = 1.5
    # Two ribs on every wall: the head turns sharply at each, and the ripples show after it.
    for fx in (-hx * 0.5, hx * 0.5):
        _box(tris, fx - 3, -hy - rib, 0, fx + 3, -hy + 0.3, height)
        _box(tris, fx - 3, hy - 0.3, 0, fx + 3, hy + rib, height)
    for fy in (-hy * 0.5, hy * 0.5):
        _box(tris, -hx - rib, fy - 3, 0, -hx + 0.3, fy + 3, height)
        _box(tris, hx - 0.3, fy - 3, 0, hx + rib, fy + 3, height)
    # One dot on the right wall (parallel to Y: X-axis ripples) and two on the back wall (parallel to X: Y-axis ripples).
    mid = height / 2
    _box(tris, hx, -1, mid - 1, hx + 0.6, 1, mid + 1)
    _box(tris, -4 - 1, hy, mid - 1, -4 + 1, hy + 0.6, mid + 1)
    _box(tris, 4 - 1, hy, mid - 1, 4 + 1, hy + 0.6, mid + 1)
    _ticks(tris, -hx, -hy, height)
    return tris


def _build_pillars(p):
    tris = []
    for cx in (-15.0, 15.0):
        _box(tris, cx - 5, -5, 0, cx + 5, 5, p["height"])
    _ticks(tris, -20.0, -5.0, p["height"])
    return tris


def model_triangles(test_id, params):
    p = normalise(test_id, params)
    kind = test(test_id)["model"]
    if kind == "bands":
        return _build_bands(test_id, p)
    if kind == "tube":
        return _build_tube(p)
    if kind == "ringing":
        return _build_ringing(p)
    return _build_pillars(p)


def model_stl(test_id, params):
    """The test's tower as a binary STL (millimetres, resting on z = 0, centred on x = 0 and y = 0)."""
    tris = model_triangles(test_id, params)
    out = bytearray(b"Deja Vu1 calibration tower".ljust(80, b" "))
    out += struct.pack("<I", len(tris))
    for a, b, c in tris:
        n = _cross((b[0] - a[0], b[1] - a[1], b[2] - a[2]), (c[0] - a[0], c[1] - a[1], c[2] - a[2]))
        length = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
        out += struct.pack("<3f", n[0] / length, n[1] / length, n[2] / length)
        for v in (a, b, c):
            out += struct.pack("<3f", *v)
        out += b"\x00\x00"
    return bytes(out)


def catalog():
    """The tests for the screen: what each is for, its values with limits and defaults, and the printer commands it needs."""
    return [{
        "id": t, "title": TESTS[t]["title"], "what": TESTS[t]["what"], "needs": TESTS[t]["needs"],
        "params": TESTS[t]["params"], "look_for": TESTS[t]["look_for"], "saves": TESTS[t]["saves"]
    } for t in ORDER]
