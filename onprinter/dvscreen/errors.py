"""
The printer's problem codes in plain words, for the printer screen.

The facts come from Snapmaker's own error table (backend/reference/u1_error_codes.json, copied next to this file
by the installer): its title, its details and the guide or video it points to. This module adds only two things,
both in Deja Vu1's own words and both drawn from the table itself:

  * a plain headline for each of the table's 32 titles ("Toolhead Picking Failure" -> "A toolhead wasn't picked up")
  * the details split into "what happened" (the first sentence) and numbered steps (the rest)

What the level means for the print (paused, stopped, carries on) and whether you need to act come from the table's
own severity rows. A code the table does not list says so, with what its four groups still tell.
"""

import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
_CANDIDATES = [os.path.join(HERE, "u1_error_codes.json"),
               os.path.join(HERE, "..", "..", "backend", "reference", "u1_error_codes.json")]
CODE_RE = re.compile(r"\b(\d{4})-(\d{4})-(\d{4})-(\d{4})\b")
WIKI = "https://wiki.snapmaker.com/en/snapmaker_u1/"

PLAIN = {
    "Axis Movement Anomaly": "Something got in the way of a moving part",
    "Calibration Anomaly": "A calibration didn't finish",
    "Chamber Temperature Exceeded": "It's too hot inside the printer",
    "Detection Anomaly": "A check before printing didn't pass",
    "Extrusion Anomaly": "Filament isn't coming out as it should",
    "Extrusion Blockage": "The nozzle looks blocked",
    "Extrusion Flow Exceeded": "The file pushes filament faster than the head can melt it",
    "Extrusion Length Exceeded": "The file asks for one very long push of filament",
    "Filament Anomaly": "Something is wrong with the filament",
    "Filament Loading Anomaly": "Filament didn't load",
    "Filament Not Loaded": "A head the file needs has no filament",
    "Filament Pre-loading Anomaly": "Filament didn't feed to the head",
    "Filament Unloading Anomaly": "Filament didn't unload",
    "Flow Calibration Anomaly": "The flow calibration didn't finish",
    "Gcode Error": "The print file has a command the printer can't run",
    "Heated Bed Detection Anomaly": "The bed's sensor needs a look",
    "Heated Bed Temperature Exceeded": "The bed got hotter than allowed",
    "Homing Anomaly": "The printer couldn't find its start position",
    "Manual Loading Anomaly": "Hand-loaded filament didn't go in",
    "Motor Driver Anomaly": "A motor reported a problem",
    "Nozzle Temperature Anomaly": "A nozzle's temperature looks wrong",
    "Nozzle Temperature Out of Range": "A nozzle is outside its safe temperature",
    "Printing Anomaly": "The print hit a problem",
    "Sensor Anomaly": "A sensor isn't answering",
    "System Anomaly": "The printer's system reported a problem",
    "System Failed to Start": "Part of the printer didn't start",
    "Temperature Anomaly": "A temperature looks wrong",
    "Toolhead Maintenance": "A toolhead is due for cleaning",
    "Toolhead Parking Failure": "A toolhead didn't park in its dock",
    "Toolhead Picking Failure": "A toolhead wasn't picked up",
    "Toolhead Swapping Anomaly": "A toolhead change went wrong",
    "Toolhead Swapping Failure": "A toolhead change failed",
}
EFFECT_WORDS = {
    "paused": "The print is paused and waits for you.",
    "stopped": "The print has stopped.",
    "continues": "The print carries on.",
}
LEVEL_NAMES = {0: "Note", 1: "Notice", 2: "Warning", 3: "Error"}

_table = None


def table():
    global _table
    if _table is None:
        _table = {"codes": {}, "levels": {}, "modules": {}, "articles": {}, "videos": {}}
        for path in _CANDIDATES:
            if os.path.exists(path):
                with open(path, encoding="utf-8") as fh:
                    _table = json.load(fh)
                break
    return _table


def find(text):
    m = CODE_RE.search(str(text or ""))
    return "-".join(m.groups()) if m else None


def from_numbers(level, ident, index, number):
    try:
        parts = [int(level), int(ident), int(index), int(number)]
    except (TypeError, ValueError):
        return None
    if any(p < 0 or p > 9999 for p in parts):
        return None
    return "%04d-%04d-%04d-%04d" % tuple(parts)


def _sentences(text):
    parts = re.split(r"(?<=[.!?])\s+", str(text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def _effect(level):
    row = table()["levels"].get(str(level)) or {}
    said = str(row.get("print_effect", "")).lower()
    if "paused" in said:
        return "paused"
    if "stopped" in said:
        return "stopped"
    return {2: "paused", 3: "stopped"}.get(level, "continues")


def explain(code, message=None):
    """Everything the screen shows for one code. Never None for a well-formed code."""
    m = CODE_RE.search(str(code or ""))
    if not m:
        return None
    level, module, sub, issue = (int(g) for g in m.groups())
    code = "-".join(m.groups())
    t = table()
    entry = t["codes"].get(code)
    effect = _effect(level)
    out = {
        "code": code, "level": level, "level_name": LEVEL_NAMES.get(level, "Problem"), "effect": effect,
        "effect_words": EFFECT_WORDS[effect], "known": bool(entry),
        "module_name": t["modules"].get("%04d" % module) or "Part %04d" % module,
        "action": (t["levels"].get(str(level)) or {}).get("user_action", ""),
        "head": sub + 1 if module in (523, 525) and sub < 4 else None,
        "guide": None, "video": None,
    }
    if entry:
        said = _sentences(entry.get("details"))
        out["title"] = entry.get("title", "")
        out["headline"] = PLAIN.get(out["title"], out["title"])
        out["happened"] = said[0] if said else ""
        out["steps"] = said[1:]
        if entry.get("article"):
            out["guide"] = WIKI + entry["article"]
        if entry.get("video"):
            out["video"] = "https://www.youtube.com/watch?v=" + entry["video"]
    else:
        out["title"] = ""
        out["headline"] = "%s: %s" % (out["level_name"], out["module_name"])
        out["happened"] = ("Snapmaker's error table doesn't list this code. It's a %s from the %s." %
                           (out["level_name"].lower(), out["module_name"].lower()))
        out["steps"] = []
        out["guide"] = WIKI + "troubleshooting/u1_error_codes"
    if message and not out["steps"]:
        out["printer_said"] = str(message)[:240]
    return out
