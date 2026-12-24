"""
The printer's problem codes in plain words, for the printer screen.

The facts come from Snapmaker's own error table (backend/reference/u1_error_codes.json, copied next to this file
by the installer): its title, its details and the guide or video it points to. This module adds only two things,
both in Deja Vu1's own words and both drawn from the table itself:

  * a plain headline for each of the table's 32 titles ("Toolhead Picking Failure" -> "A toolhead wasn't picked up")
  * the details split into "what happened" (the first sentence) and numbered steps (the rest)

What the level means for the print (paused, stopped, carries on) and whether you need to act come from the table's
own severity rows. A code the table does not list says so, with what its four groups still tell.

backend/reference/u1_messages.json adds what the table leaves out, each entry with the page it came from: codes
only Snapmaker's slicer pages list, known causes Snapmaker published, and the firmware's messages that carry no
code ("Timer too close", "Move out of range"). Such a message is shown under the key "msg:<id>".
"""

import json
import os
import re
try:
    from urllib.parse import quote_plus
except ImportError:  # a very small Python without urllib: spaces are enough for a search address
    def quote_plus(text):
        return "+".join(text.split())

HERE = os.path.dirname(os.path.abspath(__file__))
_CANDIDATES = [os.path.join(HERE, "u1_error_codes.json"),
               os.path.join(HERE, "..", "..", "backend", "reference", "u1_error_codes.json")]
_EXTRA = [os.path.join(HERE, "u1_messages.json"),
          os.path.join(HERE, "..", "..", "backend", "reference", "u1_messages.json")]
MSG_PREFIX = "msg:"
CODE_RE = re.compile(r"\b(\d{4})-(\d{4})-(\d{4})-(\d{4})\b")
WIKI = "https://wiki.snapmaker.com/en/snapmaker_u1/"
WATCH = "https://www.youtube.com/watch?v="
SEARCH = "https://www.youtube.com/results?search_query="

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
_extra = None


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


def extra():
    global _extra
    if _extra is None:
        _extra = {"codes": {}, "known_causes": {}, "messages": []}
        for path in _EXTRA:
            if os.path.exists(path):
                try:
                    with open(path, encoding="utf-8") as fh:
                        data = json.load(fh)
                    if isinstance(data, dict):
                        _extra.update({
                            k: data[k] for k in ("codes", "known_causes", "messages") if k in data
                        })
                except (OSError, ValueError):
                    pass
                break
    return _extra


def match_message(text):
    """The key ("msg:<id>") of the first known code-less message found in `text`, or None."""
    low = str(text or "").lower()
    if not low:
        return None
    for m in extra()["messages"]:
        if any(w in low for w in m.get("match", [])):
            return MSG_PREFIX + m["id"]
    return None


def label(key):
    """What the screen prints as the code: the code itself, or nothing for a code-less message."""
    return "" if str(key or "").startswith(MSG_PREFIX) else str(key or "")


def _explain_message(key, message):
    mid = key[len(MSG_PREFIX):]
    m = next((x for x in extra()["messages"] if x.get("id") == mid), None)
    if not m:
        return None
    level = int(m.get("level", 2))
    effect = {1: "continues", 2: "paused", 3: "stopped"}.get(level, "continues")
    if level == 1:
        effect_words = "Only that command was refused. The print, if any, carries on."
    else:
        effect_words = EFFECT_WORDS[effect]
    out = {
        "code": key, "level": level, "level_name": LEVEL_NAMES.get(level,
                                                                   "Problem"), "effect": effect,
        "effect_words": effect_words, "known": True, "module_name": "Printer message", "action": "",
        "head": None, "title": "", "headline": m.get("headline", ""),
        "happened": m.get("happened", ""), "steps": list(m.get("steps", [])), "guide": m.get("url"),
        "video": None, "source": m.get("source", ""), "related": m.get("code")
    }
    if message:
        out["printer_said"] = str(message)[:240]
    return out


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
    if str(code or "").startswith(MSG_PREFIX):
        return _explain_message(str(code), message)
    m = CODE_RE.search(str(code or ""))
    if not m:
        return None
    level, module, sub, issue = (int(g) for g in m.groups())
    code = "-".join(m.groups())
    t = table()
    entry = t["codes"].get(code)
    more = extra()["codes"].get(code) if not entry else None
    effect = _effect(level)
    out = {
        "code": code, "level": level, "level_name": LEVEL_NAMES.get(level, "Problem"),
        "effect": effect, "effect_words": EFFECT_WORDS[effect], "known": bool(entry or more),
        "module_name": t["modules"].get("%04d" % module) or "Part %04d" % module, "module": module,
        "action": (t["levels"].get(str(level)) or {}).get("user_action", ""),
        "head": sub + 1 if module in (523, 525) and sub < 4 else None, "guide": None, "video": None,
    }
    if entry:
        said = _sentences(entry.get("details"))
        out["title"] = entry.get("title", "")
        out["headline"] = PLAIN.get(out["title"], out["title"])
        out["happened"] = said[0] if said else ""
        out["steps"] = said[1:]
        if entry.get("article"):
            out["guide"] = WIKI + entry["article"]
        clip = _clip(entry)
        if clip:
            out["video"] = WATCH + clip
            out["video_title"] = (t.get("videos", {}).get(clip) or {}).get("title", "")
    elif more:
        said = _sentences(more.get("details"))
        out["title"] = more.get("title", "")
        out["headline"] = more.get("headline") or PLAIN.get(out["title"], out["title"])
        out["happened"] = said[0] if said else ""
        out["steps"] = said[1:]
        out["guide"] = more.get("url")
        out["source"] = more.get("source", "")
    else:
        out["title"] = ""
        out["headline"] = "%s: %s" % (out["level_name"], out["module_name"])
        out["happened"] = ("Snapmaker's error table doesn't list this code. It's a %s from the %s."
                           % (out["level_name"].lower(), out["module_name"].lower()))
        out["steps"] = []
        out["guide"] = WIKI + "troubleshooting/u1_error_codes"
    cause = extra()["known_causes"].get(code)
    if cause:
        out["known_cause"] = cause.get("text", "")
        out["cause_source"] = cause.get("source", "")
    if message and not out["steps"]:
        out["printer_said"] = str(message)[:240]
    if not out["video"]:
        # No video from Snapmaker for this code: a search, labelled as one, never a guessed link.
        out["search"] = SEARCH + quote_plus(" ".join(
            w for w in ("Snapmaker U1", code, out["title"]) if w))
    return out


def _clip(entry):
    """The code's own video, else the first video in the guide it points to: only links Snapmaker's wiki gives."""
    if entry.get("video"):
        return entry["video"]
    for clip in (table().get("articles", {}).get(entry.get("article") or "")
                 or {}).get("videos", []):
        if isinstance(clip, dict) and clip.get("id"):
            return clip["id"]
    return None


def help_links(info):
    """What the phone sheet can open for a problem, best first: (kind, button word, address, what it is)."""
    links = []
    if info.get("video"):
        links.append(("video", "Video", info["video"], info.get("video_title")
                      or "Snapmaker's video"))
    if info.get("guide"):
        links.append(("guide", "Guide", info["guide"], "Snapmaker's guide"))
    if info.get("search"):
        links.append(("search", "Search", info["search"], "A YouTube search for this code"))
    return links
