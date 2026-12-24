"""
gcode_tools.py
==============

Reads a G-code print file the way the printer will: line by line, tracking
where the nozzle is, whether it is extruding, which toolhead is active and
what temperature was asked for. One pass produces everything the dashboard
needs from a file:

  - metadata the slicer wrote into its comments (time, grams, colours,
    materials, settings) and any embedded preview thumbnail
  - a pre-flight risk check: moves outside the U1's build volume, the
    nozzle below the bed, a toolhead the U1 doesn't have, travel moves
    below plastic that is already printed (a collision risk), commands that
    rewrite the printer's own settings (motor current, saved offsets, its
    configuration file), and more
  - a down-sampled toolpath for the 3D viewer
  - small, validated edits: change one number, comment a line out, insert
    one command - never anything that can't be checked first

This is a reader, not a slicer or a simulator of the firmware. It checks
the coordinates actually written in the file; it cannot see inside Klipper
macros such as PRINT_START, which run on the printer.
"""

import json
import math
import re

import machines

BUILD_X, BUILD_Y, BUILD_Z = 270.0, 270.0, 270.0   # Snapmaker U1, mm
# Snapmaker Orca's U1 profile places the printable area 0.5-270.5 by
# 1-271, so allow a little slack before calling an extrusion out of bounds.
BOUNDS_SLACK = 1.5
TRAVEL_SLACK = 5.0
VALID_TOOLS = {0, 1, 2, 3}
# OrcaSlicer, Snapmaker Orca, PrusaSlicer and Cura name it so
_TOWER = re.compile(r"(?:prime|wipe)[ _-]?tower", re.I)
MAX_NOZZLE_C = 300
MAX_COMMAND_LENGTH = 200
# different command words kept per file, for the check against the printer's own list
MAX_COMMAND_NAMES = 300
# A colour from a file's metadata: #RRGGBB, optionally with alpha (#RRGGBBAA).
_HEX_COLOUR = re.compile(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?")
MAX_SEGMENTS = 60000
FILAMENT_DIAMETER_MM = 1.75

# Typical published densities (g/cm^3) for common filaments. Used only when
# the slicer didn't already write the grams into the file.
DENSITY = {"PLA": 1.24, "PETG": 1.27, "ABS": 1.04, "ASA": 1.07, "TPU": 1.21,
           "PC": 1.20, "PA": 1.14, "PVA": 1.23}

_WORD = re.compile(r"([A-Za-z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")
_KV = re.compile(r"^;\s*([A-Za-z0-9_ \[\]\(\)\-]+?)\s*[=:]\s*(.*)$")
_COMMAND_OK = re.compile(r"^[GMT]\d{1,4}(\.\d)?(\s+[A-Z][-+]?(\d+\.?\d*|\.\d+)?)*$")
_MACRO_OK = re.compile(r"^[A-Z_][A-Z0-9_]{1,60}(\s+[A-Z_][A-Z0-9_]*=[^\s;]{1,40})*$")
_FORBIDDEN = {
    "M112": "M112 is an emergency stop - it doesn't belong in a print file",
    "FIRMWARE_RESTART": "A firmware restart would abort the print",
    "RESTART": "A restart would abort the print",
    "SAVE_CONFIG": "SAVE_CONFIG rewrites the printer's configuration file and restarts its "
                   "software, which would end the print"
}

# Commands a print file has no reason to run: they change what the printer keeps or how its motors and heaters are
# driven. Worded from Klipper's own G-Codes reference (docs/G-Codes.md); none is something a slicer writes. A file that
# holds one is listed by Confirm Print before it prints, and the dashboard won't insert one into a file or take one
# from the Console on another device. SET_GCODE_VARIABLE is left out on purpose: printer profiles use it to pass
# settings to their own macros, so flagging it would warn about ordinary files.
FIRMWARE_SETTING = {
    "Z_OFFSET_APPLY_ENDSTOP": "turns the current Z offset into a permanent change to the printer's "
                              "Z endstop setting",
    "Z_OFFSET_APPLY_PROBE": "turns the current Z offset into a permanent change to the probe's "
                            "saved offset",
    "PID_CALIBRATE": "runs a heater tuning test (the heater cycles on and off around a target) and "
                     "can change the printer's saved heater settings",
    "SET_TMC_CURRENT": "changes the current sent to a motor driver",
    "SET_TMC_FIELD": "changes a motor driver's register directly, with no sanity checks on the "
                     "value",
    "SET_EXTRUDER_ROTATION_DISTANCE": "changes how far the extruder pushes filament for each motor "
                                      "turn",
    "FORCE_MOVE": "moves a stepper motor without the printer's position and limit checks",
    "SET_KINEMATIC_POSITION": "tells the printer it is somewhere it may not be, so every limit "
                              "check after it can be wrong",
    "STEPPER_BUZZ": "shakes a stepper motor back and forth ten times (a connection test)",
    "MANUAL_STEPPER": "moves an auxiliary stepper outside the toolhead's own checks",
}


def firmware_setting(command):
    """Why this one command changes the printer's settings or drive (a sentence), or None. Reads it as Klipper does."""
    head = klipper_command(str(command or ""))[0]
    # the other forbidden ones are the Console's emergency tools
    if head == "SAVE_CONFIG":
        return _FORBIDDEN[head]
    if head in FIRMWARE_SETTING:
        return f"{head} {FIRMWARE_SETTING[head]}"
    return None


# ---------------------------------------------------------------------------
# Metadata the slicer writes into comments
# ---------------------------------------------------------------------------

def _duration_to_hours(text):
    """'1h 2m 3s', '2d 1h 5m', or a plain number of seconds."""
    text = text.strip()
    if re.fullmatch(r"\d+(\.\d+)?", text):
        return float(text) / 3600.0
    total = 0.0
    for amount, unit in re.findall(r"(\d+(?:\.\d+)?)\s*([dhms])", text):
        total += float(amount) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[unit]
    return total / 3600.0 if total else None


def _split_list(value):
    return [v.strip() for v in re.split(r"[;,]", value) if v.strip()]


def parse_metadata(text):
    """Settings and summary figures the slicer left in comment lines."""
    settings = {}
    in_picture = False
    for line in text.splitlines():
        if not line.startswith(";"):
            continue
        # Embedded preview pictures are base64 text; their padding ("=")
        # would otherwise read as a "key = value" setting.
        if re.match(r";\s*thumbnail(?:_PNG|_JPG|_QOI)?\s+begin", line):
            in_picture = True
            continue
        if in_picture:
            in_picture = not re.match(r";\s*thumbnail(?:_PNG|_JPG|_QOI)?\s+end", line)
            continue
        match = _KV.match(line)
        if match:
            key = match.group(1).strip().lower()
            if key.startswith("thumbnail"):
                continue
            settings.setdefault(key, match.group(2).strip())

    meta = {"settings": settings}
    for key in ("estimated printing time (normal mode)", "estimated printing time",
                "model printing time", "total estimated time"):
        if key in settings:
            hours = _duration_to_hours(settings[key])
            if hours:
                meta["estimated_hours"] = round(hours, 3)
                break
    for key in ("total filament used [g]", "filament used [g]", "total filament weight [g]"):
        if key in settings:
            try:
                meta["filament_grams"] = round(sum(float(v) for v in _split_list(settings[key])), 2)
                break
            except ValueError:
                pass
    if "filament_type" in settings:
        meta["filament_types"] = _split_list(settings["filament_type"])
    if settings.get("curr_bed_type"):
        # The plate the file was sliced for (Smooth PEI Plate, Textured PEI Plate...): plugin checks read it.
        meta["bed_type"] = str(settings["curr_bed_type"])[:60]
    for key in ("filament_colour", "filament_color", "extruder_colour"):
        if key in settings:
            # Only real hex colours: the value ends up in style attributes in
            # the browser, so anything else (a url(...), say) is dropped here.
            meta["filament_colours"] = [
                c for c in _split_list(settings[key]) if _HEX_COLOUR.fullmatch(c)
            ]
            break
    for key in ("total layer number", "total layers count", "total_layer_count"):
        if key in settings and settings[key].isdigit():
            meta["layers"] = int(settings[key])
            break
    # extruder_layer_height: per-toolhead layer heights, written by the
    # mixed-nozzle slicer forks (see layer_planner.py).
    for key in ("layer_height", "nozzle_diameter", "extruder_layer_height", "printer_model",
                "printer_settings_id", "print_settings_id"):
        if key in settings:
            meta[key] = settings[key]
    return meta


def extract_thumbnail(text):
    """
    The largest embedded preview as a data: URI, or None. Orca, Prusa and
    Bambu slicers all write it as base64 PNG between
    '; thumbnail begin WxH LEN' and '; thumbnail end'.
    """
    best, current, size = None, None, 0
    for line in text.splitlines():
        stripped = line.strip()
        begin = re.match(r";\s*thumbnail(?:_PNG)?\s+begin\s+(\d+)x(\d+)", stripped)
        if begin:
            current, size = [], int(begin.group(1)) * int(begin.group(2))
            continue
        if current is not None:
            if re.match(r";\s*thumbnail(?:_PNG)?\s+end", stripped):
                if best is None or size > best[0]:
                    best = (size, "".join(current))
                current = None
            else:
                current.append(stripped.lstrip("; ").strip())
    if not best:
        return None
    return "data:image/png;base64," + best[1]


# ---------------------------------------------------------------------------
# The one pass over every move
# ---------------------------------------------------------------------------

def _words(code):
    return {letter.upper(): float(value) for letter, value in _WORD.findall(code)}


# Klipper's own G-code tokeniser (klippy/gcode.py: GCodeDispatch.args_r and
# _process_commands): the line is stripped, cut at ";", upper-cased and split
# into letter/value pairs - so "g1x300e5" is G1 X300 E5 and a leading
# "N123" line number is skipped. Parentheses are NOT comments to Klipper.
_ARGS_R = re.compile(r"([A-Z_]+|[A-Z*/])")
# Characters Python's splitlines() breaks on but Klipper (which splits at
# "\n" only) does not.
_OTHER_BREAKS = ("\r", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029")
_EXT_PARAM = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=(\S+)")
MAX_BED_C = 120
# Snapmaker's U1 specifications give 100 °C as the bed's maximum (snapmaker.com/snapmaker-u1/specs, read 22 December 2026).
U1_BED_C = 100


MAX_OBJECTS = 64
MAX_POLYGON_POINTS = 64


def object_definition(code):
    """
    One EXCLUDE_OBJECT_DEFINE line -> {"name", "center"?, "polygon"?}, the
    shape Klipper keeps it in (extras/exclude_object.py: the name upper-cased,
    CENTER as "x,y", POLYGON as a JSON list of [x, y] points). Slicers write
    one per object at the top of the file when "label objects" is on, which
    Snapmaker's U1 profiles turn on - it's what lets one object be skipped
    mid-print. None if the line names nothing.
    """
    ext = _extended(code)
    name = ext.get("NAME", "").upper()
    if not name or len(name) > 128:
        return None
    obj = {"name": name}
    center = [_num(v) for v in ext.get("CENTER", "").split(",")]
    if len(center) == 2 and None not in center:
        obj["center"] = [round(v, 2) for v in center]
    try:
        raw = json.loads(ext["POLYGON"]) if "POLYGON" in ext else None
    except ValueError:
        raw = None
    if isinstance(raw, list):
        points = [
            [round(float(p[0]), 2), round(float(p[1]), 2)]
            for p in raw
            if isinstance(p, list) and len(p) == 2 and all(isinstance(v, (int, float)) for v in p)
        ]
        if len(points) >= 3:
            step = max(1, -(-len(points) // MAX_POLYGON_POINTS))
            obj["polygon"] = points[::step]
    return obj


def klipper_command(raw):
    """(command, params, code) for one line, exactly as Klipper reads it."""
    line = raw.strip()
    cpos = line.find(";")
    if cpos >= 0:
        line = line[:cpos]
    parts = _ARGS_R.split(line.upper())
    n = len(parts)
    cmd = ""
    if n >= 3 and parts[1] != "N":
        cmd = parts[1] + parts[2].strip()
    elif n >= 5 and parts[1] == "N":
        cmd = parts[3] + parts[4].strip()
    params = {parts[i]: parts[i + 1].strip() for i in range(1, n, 2)}
    return cmd, params, line


def _extended(code):
    return {k.upper(): v for k, v in _EXT_PARAM.findall(code)}


def _num(value):
    """A parameter as Klipper's get_float reads it; None if it isn't a finite number."""
    if value is None:
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _arc_points(start, end, i, j, clockwise, max_step_mm=1.0):
    """Points along a G2/G3 arc (centre = start + I,J), the way the printer will sweep it."""
    cx, cy = start["X"] + i, start["Y"] + j
    r = math.hypot(i, j)
    a0 = math.atan2(start["Y"] - cy, start["X"] - cx)
    a1 = math.atan2(end["Y"] - cy, end["X"] - cx)
    sweep = a1 - a0
    if clockwise:
        if sweep >= -1e-9:
            sweep -= 2 * math.pi
    elif sweep <= 1e-9:
        sweep += 2 * math.pi
    steps = max(1, min(720, int(abs(sweep) * r / max_step_mm)))
    points = []
    for k in range(1, steps + 1):
        a = a0 + sweep * k / steps
        z = start["Z"] + (end["Z"] - start["Z"]) * k / steps
        points.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
    points[-1] = (end["X"], end["Y"], end["Z"])
    return points


def _path_length(start, points):
    total, prev = 0.0, (start["X"], start["Y"], start["Z"])
    for p in points:
        total += math.dist(prev, p)
        prev = p
    return total


def analyze(text, want_toolpath=True, machine=None):
    """
    Walk the whole file. Returns metadata, movement statistics, the
    pre-flight findings and (optionally) a toolpath for the 3D viewer.
    machine (machines.py) is the printer it is checked against; the U1 when
    not given. A printer that didn't report its size gets no bounds check,
    and a note saying so, rather than a guessed one.
    """
    m = machine or machines.U1
    who = "U1" if m.get("reference") else "printer"
    valid_tools = VALID_TOOLS if m.get("reference") else set(range(m.get("heads") or 1))
    bounded = bool(m.get("min_mm") and m.get("max_mm"))
    (lo_x, lo_y, _), (hi_x, hi_y, hi_z) = ((m["min_mm"], m["max_mm"]) if bounded else
                                           ((0, 0, 0), (0, 0, 0)))
    meta = parse_metadata(text)
    pos = {"X": 0.0, "Y": 0.0, "Z": 0.0, "E": 0.0}
    absolute, abs_e = True, True
    tool = 0
    homed = False
    heated = False
    top_printed_z = 0.0
    layer_z = None
    layer_zs = set()
    seen_print_start = False

    findings = []
    counts = {}
    objects = []

    def flag(level, code, line_no, message):
        # Keep the list readable: report the first few of each kind, count the rest.
        counts[code] = counts.get(code, 0) + 1
        if counts[code] <= 5:
            findings.append({"level": level, "code": code, "line": line_no, "message": message})

    ext_min = [math.inf] * 3
    ext_max = [-math.inf] * 3
    filament_mm = {}
    travel_mm = 0.0
    time_s = 0.0
    feed = 3000.0
    segments = []
    markers = []
    feature_names = ["Unspecified"]
    feature = 0
    tower_features, tower_mm, last_printing, head_changes = set(), {}, None, 0
    extrusion_balance, extrusion_peak = {}, {}
    layer_table=[]
    layer_index=-1
    line_count = 0
    command_words = {}

    # Lines are split where Klipper splits them - at "\n" only
    # (virtual_sdcard.py: data.split('\n')) - and each is read with Klipper's
    # own tokeniser, so what is checked here is what the printer would run.
    for line_no, raw in enumerate(text.split("\n"), start=1):
        line_count = line_no
        if re.match(r'\s*;\s*(?:LAYER_CHANGE\b|LAYER\s*:\s*\d+|layer num/total_layer_count\s*:)',
                    raw, re.I):
            layer_index += 1
            layer_table.append({'index': layer_index, 'z': None, 'line': line_no})
        height_comment=re.match(r'\s*;\s*(?:Z|Z_HEIGHT)\s*:\s*([-+0-9.eE]+)',raw,re.I)
        if height_comment and layer_table:
            try:
                comment_z = float(height_comment.group(1))
            except ValueError:
                comment_z = None
            if comment_z is not None and math.isfinite(comment_z):
                layer_table[-1]['z'] = comment_z
        feature_match = re.match(r"\s*;\s*(?:TYPE|FEATURE)\s*:\s*(.{1,80})", raw, re.I)
        if feature_match:
            name=feature_match.group(1).strip()
            if name not in feature_names and len(feature_names) < 80:
                feature_names.append(name)
                if _TOWER.search(name):
                    tower_features.add(len(feature_names) - 1)
            feature=feature_names.index(name) if name in feature_names else 0
        head, params, code = klipper_command(raw)
        if not head:
            continue
        if head in command_words:
            command_words[head][0] += 1
        elif len(command_words) < MAX_COMMAND_NAMES:
            command_words[head] = [1, line_no]
        if any(sep in code for sep in _OTHER_BREAKS):
            flag(
                "error", "line_break", line_no,
                "This line holds a line break Klipper doesn't split on (a lone carriage return or "
                "similar), so it would run several commands as one")

        if head in _FORBIDDEN:
            flag("error", "forbidden", line_no, _FORBIDDEN[head])
            continue
        if head in FIRMWARE_SETTING:
            flag(
                "warning", "firmware_" + head.lower(), line_no,
                f"{head} {FIRMWARE_SETTING[head]}. A print file has no reason to do this; check the "
                "line before printing")
            if head == "PID_CALIBRATE":
                ext = _extended(code)
                target = _num(ext.get("TARGET"))
                bed = ext.get("HEATER", "").lower() == "heater_bed"
                if target is not None and target > (MAX_BED_C if bed else MAX_NOZZLE_C):
                    flag(
                        "error", "bed_too_hot" if bed else "nozzle_too_hot", line_no,
                        f"Heats the bed to {target:.0f}°C for a tuning test; this dashboard allows "
                        f"at most {MAX_BED_C}°C"
                        if bed else
                        f"Heats the nozzle to {target:.0f}°C for a tuning test; this dashboard "
                        f"allows at most {MAX_NOZZLE_C}°C"
                    )
            continue
        if head.startswith("T") and head[1:].isdigit():
            tool = int(head[1:])
            if want_toolpath and len(markers) < 10000:
                markers.append(
                    {
                        "kind": "toolchange",
                        "line": line_no,
                        "tool": tool,
                        "layer": layer_index,
                        "position": [pos['X'], pos['Y'], pos['Z']],
                    }
                )
            if tool not in valid_tools:
                # T4 and up are how a slicer numbers the extra slots of a
                # filament add-on (multiACE: T = unit * 4 + slot, T4-T15).
                # They mean nothing to a stock U1 until the add-on's own
                # post-processor rewrites them (multiACE turns them into T0-T3
                # plus ACE_SWAP_HEAD), so a raw one is still refused - with
                # the way to fix it.
                hint = (
                    " - if this file was sliced for multiACE or another filament add-on, run the "
                    "add-on's post-processor on it first (multiACE rewrites T4-T15 into "
                    "ACE_SWAP_HEAD swaps)"
                    if 4 <= tool <= 15 and m.get("reference") else "")
                heads = f"T0-T{len(valid_tools) - 1}" if len(valid_tools) > 1 else "only T0"
                flag("error", "unknown_tool", line_no,
                     f"Asks for toolhead {head}; the {who} has {heads}{hint}")
            continue
        if head == "PRINT_START":
            seen_print_start, homed, heated = True, True, True
            continue
        if head == "G28":
            homed = True
            continue
        if head == "G90":
            absolute = True
            continue
        if head == "G91":
            absolute = False
            continue
        if head == "M82":
            abs_e = True
            continue
        if head == "M83":
            abs_e = False
            continue
        if head in ("M104", "M109", "M140", "M190", "SET_HEATER_TEMPERATURE"):
            if head == "SET_HEATER_TEMPERATURE":
                ext = _extended(code)
                heater, s = ext.get("HEATER", ""), _num(ext.get("TARGET"))
                bed = heater.lower() == "heater_bed"
            else:
                s, bed = _num(params.get("S")), head in ("M140", "M190")
            if s is not None:
                top = MAX_BED_C if bed else MAX_NOZZLE_C
                if s > top:
                    flag(
                        "error", "bed_too_hot" if bed else "nozzle_too_hot", line_no,
                        f"Sets the bed to {s:.0f}°C; this dashboard allows at most {top}°C" if bed
                        else f"Sets the nozzle to {s:.0f}°C; this dashboard allows at most {top}°C")
                elif bed and s > U1_BED_C and m.get("reference"):
                    flag(
                        "warning", "bed_over_u1", line_no,
                        f"Sets the bed to {s:.0f}°C; the U1's bed is rated to {U1_BED_C}°C, so the "
                        "printer may refuse it"
                    )
                if s >= 150 and not bed:
                    heated = True
            continue
        if head == "EXCLUDE_OBJECT_DEFINE":
            obj = object_definition(code)
            if (obj and len(objects) < MAX_OBJECTS
                    and all(o["name"] != obj["name"] for o in objects)):
                objects.append(obj)
            continue
        if head == "G92":
            for axis in ("X", "Y", "Z", "E"):
                v = _num(params.get(axis))
                if v is not None:
                    pos[axis] = v
            continue
        if head not in ("G0", "G1", "G2", "G3"):
            continue

        words = {}
        unreadable = None
        for letter, value in params.items():
            if letter in ("X", "Y", "Z", "E", "F", "I", "J", "R"):
                v = _num(value)
                if v is None:
                    unreadable = f"{letter}{value}"
                else:
                    words[letter] = v
        if unreadable is not None:
            flag("error", "unreadable_move", line_no,
                 f"Klipper can't read \"{unreadable}\" in this move and would stop the print")
            continue
        if "F" in words and words["F"] > 0:
            feed = words["F"]
        start = dict(pos)
        is_arc = head in ("G2", "G3")
        if is_arc:
            # The U1's own gcode_arcs.py refuses these - the print would stop.
            if not absolute:
                flag("error", "arc_relative", line_no,
                     f"An arc (G2/G3) in relative mode - the {who} refuses it")
                continue
            if "R" in words:
                flag("error", "arc_radius", line_no,
                     f"An arc given by R - the {who} only takes I and J")
                continue
            if not (words.get("I") or words.get("J")):
                flag("error", "arc_no_centre", line_no,
                     f"An arc (G2/G3) without I or J - the {who} refuses it")
                continue
        for axis in ("X", "Y", "Z"):
            if axis in words:
                pos[axis] = words[axis] if absolute else pos[axis] + words[axis]
        extruding = False
        if "E" in words:
            # Klipper: E is relative under M83 *or* G91 (gcode_move.py cmd_G1).
            relative_e = (not abs_e) or (not absolute)
            e_delta = words["E"] if relative_e else words["E"] - start["E"]
            pos["E"] = pos["E"] + words["E"] if relative_e else words["E"]
            balance=extrusion_balance.get(tool,0)+e_delta
            old_peak=extrusion_peak.get(tool,0)
            extrusion_balance[tool]=balance
            extrusion_peak[tool]=max(old_peak,balance)
            if want_toolpath and e_delta<0 and len(markers)<10000:
                markers.append({
                    "kind": "retraction", "line": line_no, "tool": tool, "layer": layer_index,
                    "position": [start['X'], start['Y'], start['Z']]
                })
            if e_delta > 0:
                extruding = True
                # pushing back what was retracted is no new plastic
                fresh = max(0, balance - old_peak)
                filament_mm[tool] = filament_mm.get(tool, 0.0) + fresh
                if fresh:
                    if tool != last_printing:
                        head_changes += last_printing is not None
                        last_printing = tool
                    if feature in tower_features:
                        tower_mm[tool] = tower_mm.get(tool, 0.0) + fresh

        # Every point the nozzle passes: for an arc, points along the curve
        # (it can bulge past its end points), otherwise just the end.
        if is_arc:
            points = _arc_points(start, pos, words.get("I", 0.0), words.get("J", 0.0), head == "G2")
        else:
            points = [(pos["X"], pos["Y"], pos["Z"])]

        dx, dy, dz = pos["X"] - start["X"], pos["Y"] - start["Y"], pos["Z"] - start["Z"]
        dist = _path_length(start, points)
        if dist:
            time_s += dist / (feed / 60.0)
        if not homed and dist:
            flag("warning", "move_before_home", line_no,
                 "Moves before the printer is homed (no G28 or PRINT_START yet)")
            homed = True   # report once, not for every move after

        z = pos["Z"]
        if extruding:
            if layer_table and layer_table[-1]['z'] is None:
                layer_table[-1]['z'] = z
            if not heated:
                flag("warning", "cold_extrusion", line_no,
                     "Extrudes before any nozzle heating command")
                heated = True
            if z < -0.01:
                flag("error", "below_bed", line_no,
                     f"Extrudes at Z={z:.2f} - the nozzle would press into the bed")
            for px, py, pz in points:
                if (bounded
                        and not (lo_x - BOUNDS_SLACK <= px <= hi_x + BOUNDS_SLACK and
                                 lo_y - BOUNDS_SLACK <= py <= hi_y + BOUNDS_SLACK and pz <= hi_z)):
                    flag("error", "out_of_bounds", line_no,
                         f"Extrudes at X{px:.1f} Y{py:.1f} Z{pz:.1f}, outside the {who}'s "
                         f"{hi_x - lo_x:.0f} x {hi_y - lo_y:.0f} x {hi_z:.0f} mm build volume")
                    break
                for i, v in enumerate((px, py, pz)):
                    ext_min[i] = min(ext_min[i], v)
                    ext_max[i] = max(ext_max[i], v)
            if layer_z is None or abs(z - layer_z) > 1e-6:
                layer_z = z
                layer_zs.add(round(z, 3))
            top_printed_z = max(top_printed_z, z)
        else:
            travel_mm += dist if is_arc else math.hypot(dx, dy)
            for px, py, pz in points:
                if bounded and not (lo_x - TRAVEL_SLACK <= px <= hi_x + TRAVEL_SLACK and
                                    lo_y - TRAVEL_SLACK <= py <= hi_y + TRAVEL_SLACK and
                                    pz <= hi_z + TRAVEL_SLACK):
                    flag("warning", "travel_out_of_bounds", line_no,
                         f"Travels to X{px:.1f} Y{py:.1f} Z{pz:.1f}, past the build volume - "
                         "Klipper stops the print on a move beyond its axis limits")
                    break
            if (dx or dy) and top_printed_z > 0.6 and z < top_printed_z - 0.45:
                flag("warning", "low_travel", line_no,
                     f"Travels at Z{z:.2f}, below plastic already printed up to "
                     f"Z{top_printed_z:.2f} - a collision risk")

        if want_toolpath and (dx or dy or dz or is_arc):
            prev = (start["X"], start["Y"], start["Z"])
            for p in points:
                segments.append((round(prev[0], 2), round(prev[1], 2), round(prev[2],
                                                                             2), round(p[0], 2),
                                 round(p[1], 2), round(p[2], 2), tool, 1 if extruding else 0,
                                 round(feed / 60, 2), feature, line_no, layer_index))
                prev = p

    has_extrusion = ext_min[0] != math.inf
    if not has_extrusion:
        flag("error", "no_extrusion", 0, "The file never extrudes plastic - nothing would print")
    # other printers name their start macro their own way
    if not seen_print_start and m.get("reference"):
        flag("warning", "no_print_start", 0,
             "No PRINT_START line. Snapmaker Orca's U1 profile starts every print with "
             "PRINT_START (homing, auto-feed, flow calibration); this file skips it")

    types = meta.get("filament_types") or []
    area = math.pi * (FILAMENT_DIAMETER_MM / 2) ** 2

    def grams(t, length):
        material = (types[t] if t < len(types) else (types[0] if types else "PLA")).upper()
        return length * area * DENSITY.get(material.split("-")[0], 1.24) / 1000.0

    grams_by_tool = {f"T{t}": round(grams(t, length), 2) for t, length in filament_mm.items()}
    tower = sum(grams(t, length) for t, length in tower_mm.items())
    total = sum(grams(t, length) for t, length in filament_mm.items())
    colour_changes = ({
        "head_changes": head_changes, "tower_grams": round(tower, 2),
        "tower_share": round(100.0 * tower / total, 1) if total else 0.0
    } if head_changes else None)

    for f in findings:
        extra = counts[f["code"]] - 5
        if extra > 0 and "more_like_this" not in f:
            f["more_like_this"] = extra

    if not bounded:
        flag(
            "warning", "volume_unknown", None,
            "This printer didn't report its size, so moves weren't checked against its build volume "
            "(Klipper still stops a move beyond its own limits)")
    errors = [f for f in findings if f["level"] == "error"]
    warnings = [f for f in findings if f["level"] == "warning"]
    result = {
        "meta": meta,
        "lines": line_count,
        "layers": meta.get("layers") or len(layer_zs),
        "layer_heights": sorted(layer_zs),
        "layer_table": layer_table,
        # Every command word the file calls (as Klipper reads it), with how often and the first line: the Confirm Print check against the
        # printer's own list (firmware_commands.py). Capped at MAX_COMMAND_NAMES different words.
        "commands": {
            word: {"count": n, "line": first} for word, (n, first) in command_words.items()
        },
        "commands_capped": len(command_words) >= MAX_COMMAND_NAMES,
        "nominal_motion_seconds": round(time_s, 3),
        "nominal_motion_note": "Move lengths divided by requested speeds; excludes acceleration, "
        "heating, macros and pauses",
        "bounds": (
            {"min": [round(v, 2) for v in ext_min], "max": [round(v, 2) for v in ext_max]}
            if has_extrusion
            else None
        ),
        "footprint_mm": (
            [round(ext_max[0] - ext_min[0], 1), round(ext_max[1] - ext_min[1], 1)]
            if has_extrusion
            else None
        ),
        "tools_used": sorted(f"T{t}" for t in filament_mm),
        "objects": objects,
        "filament_mm": {f"T{t}": round(v, 1) for t, v in filament_mm.items()},
        "filament_grams_by_tool": grams_by_tool,
        # What printing several colours costs: how often it swaps heads and the plastic that goes into the prime tower.
        "colour_changes": colour_changes,
        "filament_grams": meta.get("filament_grams") or round(sum(grams_by_tool.values()), 2),
        "filament_grams_source": "slicer"
        if meta.get("filament_grams")
        else "calculated from extrusion; assumes 1.75 mm filament and reference densities (PLA if "
        "material is unknown)",
        "estimated_hours": meta.get("estimated_hours") or round(time_s / 3600.0, 3),
        "estimated_hours_source": (
            "slicer"
            if meta.get("estimated_hours")
            else "nominal movement time; excludes acceleration, heating, macros and pauses"
        ),
        "travel_mm": round(travel_mm, 1),
        "preflight": {
            "verdict": "blocked" if errors else ("check" if warnings else "clear"),
            "errors": errors,
            "warnings": warnings,
            "checked_against": machines.label(m),
        },
    }
    if want_toolpath:
        result["toolpath"] = _downsample(segments)
        result["toolpath"].update(markers=markers,feature_names=feature_names,
                                   markers_capped=len(markers)>=10000,layer_table=layer_table)
    return result


def _downsample(segments):
    """Keep the viewer fast: at most MAX_SEGMENTS, spread evenly through the file."""
    total = len(segments)
    if total <= MAX_SEGMENTS:
        kept = segments
    else:
        step = total / MAX_SEGMENTS
        kept = [segments[int(i * step)] for i in range(MAX_SEGMENTS)]
    return {"segments": [list(s) for s in kept], "total_segments": total,
            "downsampled": total > MAX_SEGMENTS}


def preflight(text):
    return analyze(text, want_toolpath=False)["preflight"]


def required_filament(analysis):
    """What the file needs loaded, per toolhead, from its own metadata."""
    meta = analysis["meta"]
    colours = meta.get("filament_colours") or []
    types = meta.get("filament_types") or []
    out = []
    for tool in analysis["tools_used"]:
        i = int(tool[1:])
        out.append({
            "toolhead": tool,
            "expected_color_hex": (colours[i] if i < len(colours) else None),
            "expected_color_name": None,
            "expected_material": (types[i] if i < len(types) else (types[0] if types else None)),
            "grams": analysis["filament_grams_by_tool"].get(tool),
        })
    return out


# ---------------------------------------------------------------------------
# Viewing and small edits
# ---------------------------------------------------------------------------

def view_lines(text, offset=0, limit=200, query=None):
    lines = text.splitlines()
    offset = max(0, int(offset))
    limit = max(1, min(1000, int(limit)))
    if query:
        q = query.lower()
        hits = [i for i, line in enumerate(lines) if q in line.lower()]
        return {"total": len(lines), "matches": len(hits),
                "lines": [{"n": i + 1, "text": lines[i]} for i in hits[:limit]]}
    return {
        "total": len(lines), "offset": offset,
        "lines": [{"n": i + 1, "text": lines[i]}
                  for i in range(offset, min(len(lines), offset + limit))]
    }


def validate_command(command):
    """
    Is this a single, well-formed command we'd be willing to put in a file?
    Returns the cleaned command or raises ValueError saying why not.
    """
    command = (command or "").strip()
    if not command:
        raise ValueError("The command is empty")
    if len(command) > MAX_COMMAND_LENGTH:
        raise ValueError("The command is too long")
    if "\n" in command or "\r" in command:
        raise ValueError("Insert one command at a time")
    body = command.split(";", 1)[0].strip().upper()
    head = body.split()[0] if body else ""
    if head in _FORBIDDEN:
        raise ValueError(_FORBIDDEN[head])
    if head in FIRMWARE_SETTING:
        raise ValueError(
            f"{head} {FIRMWARE_SETTING[head]}, so it can't be put into a file from here")
    if head in ("M117", "M118"):
        # Display / echo a message: free text is the whole point.
        if not command[len(head):].strip() or not command.isprintable():
            raise ValueError(f"{head} needs a short message to show")
        return command
    if not (_COMMAND_OK.match(body) or _MACRO_OK.match(body)):
        raise ValueError(f"'{command}' doesn't look like a G-code or Klipper command")
    if head.startswith("T") and head[1:].isdigit() and int(head[1:]) not in VALID_TOOLS:
        raise ValueError("The U1 has toolheads T0-T3")
    if head in ("M104", "M109"):
        s = _words(body[len(head):]).get("S")
        if s is not None and not 0 <= s <= MAX_NOZZLE_C:
            raise ValueError(f"Nozzle temperature must be 0-{MAX_NOZZLE_C}°C")
    return command


def apply_edit(text, edit):
    """
    Apply one small edit and return the new text. Edit kinds:
      {"kind": "set_value", "line": n, "param": "S", "value": 215}
      {"kind": "comment_out", "line": n}
      {"kind": "insert", "after_line": n, "command": "M117 Hello"}
    Line numbers are 1-based, as shown in the viewer.
    """
    lines = text.split("\n")
    kind = edit.get("kind")

    def line_index(key):
        try:
            n = int(edit.get(key))
        except (TypeError, ValueError):
            raise ValueError(f"'{key}' must be a line number")
        if not 1 <= n <= len(lines):
            raise ValueError(f"Line {n} doesn't exist (the file has {len(lines)} lines)")
        return n - 1

    if kind == "comment_out":
        i = line_index("line")
        if lines[i].lstrip().startswith(";"):
            raise ValueError("That line is already a comment")
        lines[i] = "; " + lines[i] + "  ; commented out in Deja Vu1"
    elif kind == "insert":
        i = line_index("after_line")
        command = validate_command(edit.get("command"))
        lines.insert(i + 1, command + "  ; inserted in Deja Vu1")
    elif kind == "set_value":
        i = line_index("line")
        param = str(edit.get("param") or "").upper()
        if not re.fullmatch(r"[A-Z]", param):
            raise ValueError("Pick one parameter letter, like S, F or Z")
        try:
            value = float(edit.get("value"))
        except (TypeError, ValueError):
            raise ValueError("The new value must be a number")
        code, sep, comment = lines[i].partition(";")
        head = code.strip().split()[0].upper() if code.strip() else ""
        if not re.fullmatch(r"[GM]\d+", head):
            raise ValueError("Only G and M command lines have values to change")
        # Only look at the parameters after the command word itself, so
        # changing "M" on "M104 S200" can never rewrite the command number.
        lead = code[:len(code) - len(code.lstrip())]
        head_text, _, rest = code.strip().partition(" ")
        pattern = re.compile(r"(?<![A-Za-z])" + param + r"[-+]?(\d+\.?\d*|\.\d+)", re.IGNORECASE)
        if not pattern.search(rest):
            raise ValueError(f"Line {i + 1} has no {param} value")
        if param == "F" and value <= 0:
            raise ValueError("A feed rate must be above zero")
        if head in ("M104", "M109") and param == "S" and not 0 <= value <= MAX_NOZZLE_C:
            raise ValueError(f"Nozzle temperature must be 0-{MAX_NOZZLE_C}°C")
        new_rest = pattern.sub(param + f"{value:g}", rest, count=1)
        trail = code[len(code.rstrip()):]
        lines[i] = lead + head_text + " " + new_rest + trail + (sep + comment if sep else "")
    else:
        raise ValueError("Unknown edit - use set_value, comment_out or insert")
    return "\n".join(lines)
