"""
The printer's own settings, as Snapmaker's screen shows them, for Deja Vu1's Settings pages.

Every command and every field name here was read from Snapmaker's published firmware source (klippy/extras of the U1's
Klipper, 19 December 2026): print_task_config.py (SET_PRINT_PREFERENCES and the fields it keeps), defect_detection.py
(DEFECT_DETECTION_CONFIG and its config) and kinematics/extruder.py (nozzle_diameter, nozzle_volume_type, switch_count,
retry_count, error_count). Nothing is guessed: a value the printer does not report shows as not reported, never as off.

Root Access: Snapmaker's screen keeps its switch as "open_root" under "system" in gui_config.json, and only Snapmaker's
screen turns it on or off; this file only reads it and whether SSH answers on the printer itself.
Standard library only.
"""
import json
import os

QUERY = {
    "print_task_config": [
        "auto_bed_leveling",
        "flow_calibrate",
        "shaper_calibrate",
        "time_lapse_camera",
        "auto_replenish_filament",
        "replenish_ignore_color",
        "filament_entangle_detect",
        "filament_entangle_sen",
        "end_led_turn_off",
    ],
    "defect_detection": None,
    "extruder": [
        "nozzle_diameter",
        "nozzle_volume_type",
        "switch_count",
        "retry_count",
        "error_count",
    ],
    "extruder1": [
        "nozzle_diameter",
        "nozzle_volume_type",
        "switch_count",
        "retry_count",
        "error_count",
    ],
    "extruder2": [
        "nozzle_diameter",
        "nozzle_volume_type",
        "switch_count",
        "retry_count",
        "error_count",
    ],
    "extruder3": [
        "nozzle_diameter",
        "nozzle_volume_type",
        "switch_count",
        "retry_count",
        "error_count",
    ],
}

# (field in print_task_config, SET_PRINT_PREFERENCES word, words on screen)
CALIBRATE_FIRST = (
    ("auto_bed_leveling", "BED_LEVEL", "Bed leveling"),
    ("flow_calibrate", "FLOW_CALIBRATE", "Flow calibration"),
    ("shaper_calibrate", "SHAPER_CALIBRATE", "Vibration compensation"),
)
PREFERENCES = (
    ("auto_replenish_filament", "AUTO_REPLENISH_FILAMENT", "Auto refill"),
    ("replenish_ignore_color", "REPLENISH_IGNORE_COLOR", "Refill ignores colour"),
    ("filament_entangle_detect", "FILAMENT_ENTANGLE_DETECT", "Tangle detection"),
    ("time_lapse_camera", "TIME_LAPSE_CAMERA", "Time-lapse camera"),
    ("end_led_turn_off", "END_LED_TURN_OFF", "Light off at the end"),
)
SENSITIVITIES = ("low", "medium", "high")
# (key in defect_detection, DEFECT_DETECTION_CONFIG word, words on screen)
DETECTION = (
    ("main_enable", "MAIN_ENABLE", "Detection with the camera"),
    ("clean_bed", "CLEAN_BED_ENABLE", "Something left on the bed"),
    ("noodle", "NOODLE_ENABLE", "Spaghetti (a print come loose)"),
    ("wraphead", "WRAPHEAD_ENABLE", "Filament wrapped round a head"),
)
HEADS = ("extruder", "extruder1", "extruder2", "extruder3")
GUI_CONFIG = os.environ.get("DEJAVU_GUI_CONFIG", "/home/lava/printer_data/config/gui_config.json")
PROC_TCP = ("/proc/net/tcp", "/proc/net/tcp6")


def _flag(v):
    return bool(v) if isinstance(v, (bool, int)) and not isinstance(v, float) else None


def preferences(status, rows=PREFERENCES + CALIBRATE_FIRST):
    """{field: True | False | None} for the print preferences; None when the printer does not report one."""
    ptc = (status or {}).get("print_task_config")
    ptc = ptc if isinstance(ptc, dict) else {}
    return {field: _flag(ptc.get(field)) for field, _word, _label in rows}


def preference_gcode(field, on):
    """The command Snapmaker's screen sends for one switch, or ValueError for one it doesn't have."""
    for f, word, _label in PREFERENCES + CALIBRATE_FIRST:
        if f == field:
            return "SET_PRINT_PREFERENCES %s=%d" % (word, 1 if on else 0)
    raise ValueError("Not a print preference: %r" % field)


def tangle_sensitivity(status):
    ptc = (status or {}).get("print_task_config") or {}
    v = ptc.get("filament_entangle_sen") if isinstance(ptc, dict) else None
    return v if v in SENSITIVITIES else None


def tangle_gcode(level):
    if level not in SENSITIVITIES:
        raise ValueError("Pick low, medium or high")
    return "SET_PRINT_PREFERENCES FILAMENT_ENTANGLE_SEN=%s" % level


def detection(status):
    """{key: True | False | None} for camera detection, plus "sensitivity" (low, medium, high or None)."""
    dd = (status or {}).get("defect_detection")
    dd = dd if isinstance(dd, dict) else {}
    out = {"main_enable": _flag(dd.get("main_enable"))}
    for key in ("clean_bed", "noodle", "wraphead"):
        part = dd.get(key)
        out[key] = _flag(part.get("enable")) if isinstance(part, dict) else None
    part = dd.get("clean_bed")
    sen = part.get("sensitivity") if isinstance(part, dict) else None
    out["sensitivity"] = sen if sen in SENSITIVITIES else None
    return out


def detection_gcode(key, on):
    for k, word, _label in DETECTION:
        if k == key:
            return "DEFECT_DETECTION_CONFIG %s=%d" % (word, 1 if on else 0)
    raise ValueError("Not a detection switch: %r" % key)


def detection_sensitivity_gcode(level):
    """SENSITIVITY sets the bed check and the spaghetti check together, as Snapmaker's screen does."""
    if level not in SENSITIVITIES:
        raise ValueError("Pick low, medium or high")
    return "DEFECT_DETECTION_CONFIG SENSITIVITY=%s" % level


def _count(v):
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else None


def heads(status):
    """[{label, nozzle, flow, changes, retries, errors}] for each head the printer reports."""
    rows = []
    for i, name in enumerate(HEADS):
        ex = (status or {}).get(name)
        if not isinstance(ex, dict) or not ex:
            continue
        try:
            nozzle = float(ex.get("nozzle_diameter"))
        except (TypeError, ValueError):
            nozzle = None
        flow = ex.get("nozzle_volume_type")
        rows.append({
            "label": "Head %d" % (i + 1), "nozzle": nozzle,
            "flow": {"standard": "Standard",
                     "high_flow": "High flow"}.get(flow, flow if isinstance(flow, str) else None),
            "changes": _count(ex.get("switch_count")), "retries": _count(ex.get("retry_count")),
            "errors": _count(ex.get("error_count"))
        })
    return rows


def root_switch(path=None):
    """True or False from Snapmaker's screen's own setting, None when the file can't be read."""
    try:
        with open(path or GUI_CONFIG, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    system = data.get("system") if isinstance(data, dict) else None
    v = system.get("open_root") if isinstance(system, dict) else None
    return bool(v) if isinstance(v, (bool, int)) else None


def ssh_listening(paths=PROC_TCP, port=22):
    """True when something on the printer listens on the SSH port (read from the kernel's table; nothing is sent)."""
    want = ":%04X" % port
    seen = False
    for path in paths:
        try:
            with open(path, encoding="ascii") as fh:
                lines = fh.readlines()[1:]
        except OSError:
            continue
        seen = True
        for line in lines:
            parts = line.split()
            # 0A is LISTEN
            if len(parts) > 3 and parts[1].upper().endswith(want) and parts[3] == "0A":
                return True
    return False if seen else None


def root_words(switch, listening):
    """One sentence for the Root Access row."""
    if switch and listening:
        return "On. SSH answers on this printer, which is what Deja Vu1 uses to put its screen on and update it."
    if switch and not listening:
        return "On in Snapmaker's settings, but SSH isn't answering yet. Deja Vu1's network helper starts it within " \
               "a minute."
    if switch is False and listening:
        return "Off in Snapmaker's settings, though SSH still answers until the next restart."
    if switch is False:
        return "Off. Turn it on in Snapmaker's screen: Settings, Maintenance, Root Access."
    if listening:
        return "SSH answers on this printer."
    return "Not reported. Snapmaker's screen shows it under Settings, Maintenance, Root Access."


def root_short(switch, listening):
    """A word or two for Root Access where a sentence has no room."""
    if switch:
        return "on" if listening else "on, SSH starting"
    if switch is False:
        return "off"
    return "SSH answers" if listening else "not reported"


def log_tail(path, lines=40, max_bytes=16384):
    """The last lines of a log, newest last; [] when there is none."""
    try:
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - max_bytes))
            text = fh.read().decode("utf-8", "replace")
    except OSError:
        return []
    rows = [line.rstrip() for line in text.splitlines() if line.strip()]
    if size > max_bytes and rows:
        rows = rows[1:]                       # the first line may be cut
    return rows[-lines:]
