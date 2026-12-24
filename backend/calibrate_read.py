"""
calibrate_read.py
=================

What the calibration helpers read from the printer and how they read what it says back. Pure functions: no network, no files.

Everything here was written from Klipper's documentation (G-Codes.md, Config_checks.md, Measuring_Resonances.md) and from what the U1's published
printer software says it prints and reports (read 11 December 2026). The facts the helpers rest on:

- `PID_CALIBRATE HEATER=<name> TARGET=<temperature>` heats that heater, cycles it around the target and prints
  "PID parameters: pid_Kp=... pid_Ki=... pid_Kd=...". Stock Klipper then waits for SAVE_CONFIG. The U1's own copy also writes the result into a
  JSON file of its own for that heater and applies it, unless the heater's config says `ignore_pid_json: True`, so on a U1 nothing needs saving.
- `SHAPER_CALIBRATE` on the U1 homes if needed, picks head T0, shakes the head along X then Y while its accelerometer listens, prints what it
  fitted and, with no SAVE_CONFIG, applies and keeps the result itself (it calls its own SET_INPUT_SHAPER, which writes the printer's own file).
  It keeps its configured `fixed_shaper` type (mzv unless the config says otherwise) and the frequency fitted for it.
  `SET_INPUT_SHAPER` with no values changes nothing and reports the shaper now in use.
- Each head's status carries `extruder_offset` (X, Y, Z in mm) and the multi-head offset calibration is a screen-guided job with physical steps
  (cleaning nozzles, checking the plate) that Deja Vu1 reads but does not start.

Never invent a figure: a value the printer did not report is None.
"""
import re

PID_LINE = re.compile(
    r"pid_kp\s*=\s*([0-9]+(?:\.[0-9]+)?)\s+pid_ki\s*=\s*([0-9]+(?:\.[0-9]+)?)\s+pid_kd\s*=\s*([0-9]+(?:\.[0-9]+)?)",
    re.I)
FIT_LINE = re.compile(
    r"fitted shaper '([a-z0-9_]+)' frequency = ([0-9]+(?:\.[0-9]+)?) hz \(vibrations = ([0-9]+(?:\.[0-9]+)?)%,"
    r" smoothing ~= ([0-9]+(?:\.[0-9]+)?)\)",
    re.I,
)
PICK_LINE = re.compile(
    r"\b(recommended|selected) shaper_type_([xy]) = ([a-z0-9_]+), shaper_freq_\2 = ([0-9]+(?:\.[0-9]+)?) hz",
    re.I)
STATE_LINE = re.compile(
    r"shaper_type_([xy]):([a-z0-9_]+)\s+shaper_freq_\1:([0-9]+(?:\.[0-9]+)?)\s+damping_ratio_\1:([0-9]+(?:\.[0-9]+)?)",
    re.I)
RANGE_LINE = re.compile(
    r"input shaper ([xy]) frequency out of range, using default: ([0-9]+(?:\.[0-9]+)?) hz", re.I)

HEADS = ("T0", "T1", "T2", "T3")
BED_HEATER = "heater_bed"
COMMANDS = ("PID_CALIBRATE", "SHAPER_CALIBRATE", "SET_INPUT_SHAPER")

# The printer's machine state numbers (an enumeration in its software, so a JSON number).
MAIN_STATES = {
    0: "idle", 1: "printing", 2: "calibrating the head offsets", 3: "levelling the bed",
    4: "calibrating the flow", 5: "calibrating the vibration compensation",
    6: "upgrading its firmware", 7: "in an abnormal state", 8: "adjusting the bed screws",
    9: "loading filament", 10: "unloading filament", 11: "loading filament by hand",
    12: "calibrating a park point by hand", 13: "calibrating the origin"
}
CALIBRATING_STATES = (2, 3, 4, 5, 12, 13)


def _num(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and value == value and abs(value) != float("inf"):
        return float(value)
    return None


def _clean(line):
    """A line of the printer's own reply without Klipper's "// " (information) or "!! " (error) mark."""
    text = str(line or "").strip()
    for mark in ("//", "!!"):
        if text.startswith(mark):
            text = text[len(mark):].strip()
    return text


def _lines(lines):
    """Every line in what the printer said: one reply can carry several lines."""
    out = []
    for item in lines or []:
        for part in str(item if item is not None else "").splitlines():
            part = _clean(part)
            if part:
                out.append(part)
    return out


def errors_in(lines):
    """The printer's own error replies ("!! ..." lines), in order."""
    out = []
    for item in lines or []:
        for part in str(item if item is not None else "").splitlines():
            if part.strip().startswith("!!"):
                out.append(_clean(part))
    return out


def parse_pid(lines):
    """The last "PID parameters" the printer printed: {"kp", "ki", "kd"} or None."""
    found = None
    for text in _lines(lines):
        m = PID_LINE.search(text)
        if m:
            found = {"kp": float(m.group(1)), "ki": float(m.group(2)), "kd": float(m.group(3))}
    return found


def parse_shaper(lines):
    """
    What a SHAPER_CALIBRATE run said: {"x": axis, "y": axis} with only the axes it spoke of. An axis holds `fits` (every shaper it
    tried: type, frequency, vibrations left in percent, smoothing), `recommended` and `selected` ({"type", "freq"}) and `default_used`
    (the printer found the fitted frequency out of range and used its own default instead; the default is then in `selected`).
    The fits are collected in the order the printer printed them: those before an axis's "Recommended" line belong to that axis.
    """
    axes, pending = {}, []

    def axis_of(letter):
        return axes.setdefault(
            letter, {"fits": [], "recommended": None, "selected": None, "default_used": False})

    for text in _lines(lines):
        m = FIT_LINE.search(text)
        if m:
            pending.append({
                "type": m.group(1).lower(), "freq": float(m.group(2)),
                "vibrations": float(m.group(3)), "smoothing": float(m.group(4))
            })
            continue
        m = PICK_LINE.search(text)
        if m:
            which, letter = m.group(1).lower(), m.group(2).lower()
            axis = axis_of(letter)
            axis[which] = {"type": m.group(3).lower(), "freq": float(m.group(4))}
            if which == "recommended":
                axis["fits"], pending = pending, []
            continue
        m = RANGE_LINE.search(text)
        if m:
            axis = axis_of(m.group(1).lower())
            axis["default_used"] = True
            axis["default_freq"] = float(m.group(2))
    for axis in axes.values():
        pick = axis.get("selected")
        # A fit describes the vibrations left at its own frequency only: when the printer swapped in its default, none applies.
        axis["fit_for_selected"] = next(
            (f for f in axis["fits"]
             if pick and f["type"] == pick["type"] and abs(f["freq"] - pick["freq"]) < 0.06), None)
        axis.pop("default_freq", None)
    return axes


def parse_shaper_state(lines):
    """The shaper in use, from the printer's reply to a bare SET_INPUT_SHAPER: {"x": {"type", "freq", "damping"}, "y": ...} or None."""
    found = {}
    for text in _lines(lines):
        for m in STATE_LINE.finditer(text):
            found[m.group(1).lower()] = {
                "type": m.group(2).lower(), "freq": float(m.group(3)), "damping": float(m.group(4))
            }
    return found or None


def settings_facts(settings):
    """
    The few things the helpers need from the printer's parsed configuration (Klipper's `configfile.settings`: every option it read, with
    the default filled in). The rest is dropped here, so a large configuration is never kept.
    """
    settings = settings if isinstance(settings, dict) else {}
    heaters = {}
    for name in (("extruder", "extruder1", "extruder2", "extruder3", BED_HEATER)):
        section = settings.get(name)
        if not isinstance(section, dict):
            continue
        ignore = section.get("ignore_pid_json")
        allow = section.get("allow_pid_calibrate")
        heaters[name] = {
            "max_temp": _num(section.get("max_temp")),
            "min_temp": _num(section.get("min_temp")),
            "control": str(section["control"]).lower()
            if section.get("control") is not None
            else None,
            "ignore_pid_json": ignore if isinstance(ignore, bool) else None,
            "allow_pid_calibrate": allow if isinstance(allow, bool) else None,
        }
    tester = settings.get("resonance_tester")
    chip = None
    if isinstance(tester, dict):
        chip = tester.get("accel_chip") or tester.get("accel_chip_x")
    return {
        "read": bool(settings), "heaters": heaters, "has_tester": isinstance(tester, dict),
        "accel_chip": str(chip) if chip else None,
        "has_shaper": isinstance(settings.get("input_shaper"), dict)
    }


def pid_kept(heater_facts):
    """
    Does the printer keep a new PID result for this heater by itself? True when the heater uses PID and the printer's own saved file is
    on (the U1's `ignore_pid_json` is False); False when that file is switched off (the result would wait for SAVE_CONFIG, which this
    app never sends); None when the printer does not say (not a U1, or no configuration read).
    """
    if not heater_facts:
        return None
    ignore = heater_facts.get("ignore_pid_json")
    if ignore is None:
        return None
    if heater_facts.get("control") not in (None, "pid"):
        return False
    return not ignore


def _pending(items, heater):
    """The PID values a heater holds waiting for SAVE_CONFIG (configfile.save_config_pending_items), or None."""
    row = (items or {}).get(heater) if isinstance(items, dict) else None
    if not isinstance(row, dict):
        return None
    low = {str(k).lower(): v for k, v in row.items()}
    try:
        got = {key: float(low["pid_" + key]) for key in ("kp", "ki", "kd")}
    except (KeyError, TypeError, ValueError):
        return None
    return got


def _offset(value):
    if (isinstance(value, (list, tuple)) and len(value) == 3
            and all(_num(v) is not None for v in value)):
        return [round(float(v), 4) for v in value]
    return None


def _heater_row(label, heater, status, facts, pending_items):
    h = (facts.get("heaters") or {}).get(heater) or {}
    return {
        "head": label, "heater": heater, "temperature": _num(status.get("temperature")),
        "target": _num(status.get("target")), "max_temp": h.get("max_temp"),
        "pid_allowed": h.get("allow_pid_calibrate"), "pid_kept": pid_kept(h) if h else None,
        "control": h.get("control"), "pid_pending": _pending(pending_items, heater)
    }


def build_reading(extruders, status, facts, commands, is_u1):
    """
    The calibration card's reading of a real printer from the objects it was asked for. `extruders` maps a head to its heater object
    ({"T0": "extruder"}), `status` is Klipper's answer ({object: {field: value}}), `facts` is `settings_facts` of its configuration (or an
    empty reading), `commands` the set of command names the printer lists (None when the list could not be read).
    """
    status = status if isinstance(status, dict) else {}
    facts = facts if isinstance(facts, dict) else settings_facts(None)
    cfg = status.get("configfile") if isinstance(status.get("configfile"), dict) else {}
    pending = cfg.get("save_config_pending_items")
    heads = []
    for label in HEADS:
        name = (extruders or {}).get(label)
        if not name:
            continue
        e = status.get(name) if isinstance(status.get(name), dict) else {}
        row = _heater_row(label, name, e, facts, pending)
        row.update({
            "offset": _offset(e.get("extruder_offset")),
            "pressure_advance": _num(e.get("pressure_advance")),
            "smooth_time": _num(e.get("smooth_time"))
        })
        heads.append(row)
    bed = None
    if isinstance(status.get(BED_HEATER), dict) or BED_HEATER in (facts.get("heaters") or {}):
        bed = _heater_row(
            "Bed", BED_HEATER,
            status.get(BED_HEATER) if isinstance(status.get(BED_HEATER), dict) else {}, facts,
            pending)
    listed = None if commands is None else {c: (c in commands) for c in COMMANDS}
    machine = (status.get("machine_state_manager") if isinstance(
        status.get("machine_state_manager"), dict) else {})
    state = machine.get("main_state")
    state = (int(state) if isinstance(state, (int, float)) and not isinstance(state, bool)
             and state == int(state) else None)
    offsets = (status.get("extruder_offset_calibration") if isinstance(
        status.get("extruder_offset_calibration"), dict) else {})
    step = offsets.get("calibration_step")
    return {
        "u1": bool(is_u1), "heads": heads, "bed": bed, "commands": listed, "shaper": {
            "has_tester": facts.get("has_tester") if facts.get("read") else None,
            "accel_chip": facts.get("accel_chip")
        }, "main_state": state,
        "main_state_words": MAIN_STATES.get(state) if state is not None else None,
        "busy": state in CALIBRATING_STATES if state is not None else None,
        "offset_step": step if isinstance(step, str) else None,
        "save_pending": cfg.get("save_config_pending")
        if isinstance(cfg.get("save_config_pending"), bool) else None
    }


def compare_offsets(older, newer):
    """
    How each head's offset differs between two kept readings. `older` and `newer` map a head to [x, y, z]. Only heads in both are
    compared; the answer says how far each axis moved in millimetres and which single move was the largest. No threshold of our own:
    whether a movement matters is for the print to show (Snapmaker suggests printing a four-colour test model).
    """
    heads, largest = [], None
    for label in HEADS:
        a, b = (older or {}).get(label), (newer or {}).get(label)
        if not (_offset(a) and _offset(b)):
            continue
        delta = [round(b[i] - a[i], 3) for i in range(3)]
        heads.append({"head": label, "delta": delta, "moved": any(abs(d) >= 0.0005 for d in delta)})
        for i, axis in enumerate("XYZ"):
            if largest is None or abs(delta[i]) > abs(largest["mm"]):
                largest = {"head": label, "axis": axis, "mm": delta[i]}
    if largest is not None and abs(largest["mm"]) < 0.0005:
        largest = None
    return {"heads": heads, "largest": largest, "changed": bool(largest)}
