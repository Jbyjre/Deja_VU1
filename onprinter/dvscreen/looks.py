"""
Whole looks for the printer screen. A look is more than colours: it also picks the layout.

  glass     the default: deep gradient, see-through panels with a lit top edge, everything on one screen
  big       Big and simple: huge numbers, two big buttons per row, read from across the room
  workshop  dense: all four heads with targets, speed and layer at a glance, small type, amber on charcoal
  daylight  light panels for a bright room or a window behind the printer

Your own look: put a .json file with the same keys in the looks folder next to the screen's settings
(see onprinter/README.md). Any key you leave out comes from the look you name in "base".
"""

import json
import os

BUILTIN = {
    "glass": {
        "label": "Glass", "about": "See-through panels on a deep gradient",
        "layout": "roomy", "wall_top": "#1B1F3B", "wall_bottom": "#0B0D18",
        "panel": "#FFFFFF", "panel_alpha": 0.10, "rim": "#8E96D8", "border": None,
        "text": "#F4F5FF", "muted": "#A7ACCF", "accent": "#7C8CFF", "accent_text": "#0B0D18",
        "ok": "#5BD69A", "warn": "#FFC15A", "bad": "#FF6B6B", "track": "#2C3155", "radius": 14,
    },
    "big": {
        "label": "Big and simple", "about": "Huge numbers you can read from across the room",
        "layout": "big", "wall_top": "#000000", "wall_bottom": "#000000",
        "panel": "#16181C", "panel_alpha": 1.0, "rim": None, "border": "#3A3F47",
        "text": "#FFFFFF", "muted": "#C9CED6", "accent": "#FFD43B", "accent_text": "#000000",
        "ok": "#51E58A", "warn": "#FFD43B", "bad": "#FF5A5A", "track": "#30343B", "radius": 12,
    },
    "workshop": {
        "label": "Workshop", "about": "Every number at once, amber on charcoal",
        "layout": "dense", "wall_top": "#17181A", "wall_bottom": "#17181A",
        "panel": "#222326", "panel_alpha": 1.0, "rim": None, "border": "#33353A",
        "text": "#ECE7DD", "muted": "#9A958C", "accent": "#FFB000", "accent_text": "#1A1200",
        "ok": "#8BD17C", "warn": "#FFB000", "bad": "#FF6E5A", "track": "#38393E", "radius": 6,
    },
    "daylight": {
        "label": "Daylight", "about": "Light and calm for a bright room",
        "layout": "roomy", "wall_top": "#EEF1F6", "wall_bottom": "#DCE2EC",
        "panel": "#FFFFFF", "panel_alpha": 0.85, "rim": "#FFFFFF", "border": "#C9D1DE",
        "text": "#141821", "muted": "#566070", "accent": "#2F6BFF", "accent_text": "#FFFFFF",
        "ok": "#178A4E", "warn": "#A86400", "bad": "#C62828", "track": "#CDD5E1", "radius": 14,
    },
}
ORDER = ["glass", "big", "workshop", "daylight"]
COLOUR_KEYS = ("wall_top", "wall_bottom", "panel", "rim", "border", "text", "muted", "accent", "accent_text",
               "ok", "warn", "bad", "track")


def _valid_colour(v):
    s = str(v or "")
    return v is None or (len(s) == 7 and s[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in s[1:]))


MAX_CUSTOM = 12
LAYOUTS = ("roomy", "big", "dense")


def clean(data, fallback_label="My look"):
    """A look someone made, checked key by key: a bad value falls back to the base look's, never a crash."""
    if not isinstance(data, dict):
        data = {}
    base_name = data.get("base") if data.get("base") in BUILTIN else "glass"
    look = dict(BUILTIN[base_name])
    for k in COLOUR_KEYS:
        if k in data and _valid_colour(data[k]):
            look[k] = data[k].upper() if data[k] else None
    if data.get("layout") in LAYOUTS:
        look["layout"] = data["layout"]
    try:
        look["panel_alpha"] = round(max(0.0, min(1.0, float(data.get("panel_alpha", look["panel_alpha"])))), 2)
    except (TypeError, ValueError):
        pass
    try:
        look["radius"] = int(max(0, min(24, int(data.get("radius", look["radius"])))))
    except (TypeError, ValueError):
        pass
    look["label"] = " ".join(str(data.get("label") or fallback_label).split())[:24] or fallback_label
    look["about"] = " ".join(str(data.get("about") or "Your own look").split())[:60]
    look["base"] = base_name
    return look


def load_custom(folder):
    """Your own looks from folder/*.json. A bad file is skipped, never a crash on the printer's screen."""
    found = {}
    if not folder or not os.path.isdir(folder):
        return found
    names = [n for n in sorted(os.listdir(folder)) if n.endswith(".json")]
    for name in names[:MAX_CUSTOM]:
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        found["custom-" + name[:-5]] = clean(data, name[:-5])
    return found


def all_looks(custom_folder=None):
    looks = dict(BUILTIN)
    looks.update(load_custom(custom_folder))
    return looks
