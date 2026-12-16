"""
Whole looks for the printer screen. A look is more than colours: it also picks the layout.

  enhanced  the plain dark printer screen, smoother, with icons on every button and small animations
  glass     the default: deep gradient, see-through panels with a lit top edge, everything on one screen
  big       Big and simple: huge numbers, two big buttons per row, read from across the room
  workshop  dense: all four heads with targets, speed and layer at a glance, small type, amber on charcoal
  daylight  light panels for a bright room or a window behind the printer
  halo      one big progress ring you can read from the door
  night     dim amber on black, for a printer in a bedroom
  paper     warm off-white with a dot grid, like a notebook
  neon      hot pink lines and cyan on deep purple
  sunset    huge numbers on a warm orange to plum sky
  carbon    every number at once, amber on carbon grey stripes
  contrast  black, white and yellow with larger text, the easiest to read

Each look also picks a material for its panels: glass (the wall shows through, blurred and bent at the edges, with
a lit top edge and a soft shadow), solid (an opaque card with a shadow) or flat (plain fills, the clearest to read).

Besides colours, a look picks a layout (roomy, big, dense or focus), a wall (gradient, glow, grid, dots, stripes or waves, drawn in
the "glow" colour) and a text size (normal or large).

Every look sits in one of four levels: Enhanced (the plain printer screen made smoother), Preset (the first four),
New (made for this release) and Yours (made in the look maker, mixed on the screen, or written by your own AI).
A look also says how icons show (full, nav or off), whether things move (motion on or off), its sound style
(soft, bright, retro, chime or wood) and, if it likes, its own tunes ("sounds", see sound.py).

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
_NEW = {
    "enhanced": {
        "label": "Enhanced", "about": "The plain dark printer screen you know, smoother, with moving icons",
        "layout": "roomy", "wall": "glow", "glow": "#24466F", "glow2": "#1A2230", "icons": "full",
        "wall_top": "#1C2028", "wall_bottom": "#0E1014", "panel": "#3A4250", "panel_alpha": 0.55, "rim": "#5D6B82",
        "border": None, "text": "#F2F5FA", "muted": "#9AA5B5", "accent": "#2F6FE0", "accent_text": "#FFFFFF",
        "ok": "#4CD787", "warn": "#FFB547", "bad": "#FF5D5D", "track": "#2B313C", "radius": 12,
        "sound_style": "soft",
    },
    "aurora": {
        "label": "Aurora", "about": "Glass panels over a soft teal and violet glow",
        "layout": "roomy", "wall": "glow", "glow": "#2DD4BF", "glow2": "#8B5CF6", "wall_top": "#0E1430",
        "wall_bottom": "#070A18", "panel": "#FFFFFF", "panel_alpha": 0.12, "rim": "#9FE7DE", "border": None,
        "text": "#F2FBFF", "muted": "#A4B8CC", "accent": "#5EEAD4", "accent_text": "#062421",
        "ok": "#6EE7A8", "warn": "#FCD34D", "bad": "#FB7185", "track": "#22304F", "radius": 16,
    },
    "halo": {
        "label": "Halo", "about": "One big progress ring you can read from the door",
        "layout": "focus", "wall": "glow", "glow": "#FF7A45", "glow2": "#7A2E8E", "wall_top": "#1A1016",
        "wall_bottom": "#0A0609", "panel": "#FFFFFF", "panel_alpha": 0.09, "rim": "#FFB59A", "border": None,
        "text": "#FFF4EE", "muted": "#C9A9A0", "accent": "#FF8A5B", "accent_text": "#200A02",
        "ok": "#7BE495", "warn": "#FFD166", "bad": "#FF5C7A", "track": "#3A2530", "radius": 18,
    },
    "blueprint": {
        "label": "Blueprint", "about": "White lines on drafting blue, every number in rows",
        "layout": "dense", "wall": "grid", "glow": "#5B8FD9", "wall_top": "#123A73", "wall_bottom": "#0D2C5A",
        "panel": "#0B2550", "panel_alpha": 0.82, "rim": None, "border": "#7FA8E6",
        "text": "#F2F7FF", "muted": "#A9C2E8", "accent": "#FFFFFF", "accent_text": "#0D2C5A",
        "ok": "#8DF0B4", "warn": "#FFE08A", "bad": "#FF9A9A", "track": "#284C85", "radius": 2,
    },
    "night": {
        "label": "Night", "about": "Dim amber on black for a printer in a bedroom",
        "layout": "big", "wall": "gradient", "wall_top": "#000000", "wall_bottom": "#000000",
        "panel": "#120A04", "panel_alpha": 1.0, "rim": None, "border": "#2A1808",
        "text": "#E39A4C", "muted": "#9C6834", "accent": "#C4702A", "accent_text": "#000000",
        "ok": "#8FA34A", "warn": "#D9822B", "bad": "#C2452D", "track": "#24160A", "radius": 12,
    },
    "paper": {
        "label": "Paper", "about": "Warm off-white with a dot grid, like a notebook",
        "layout": "roomy", "wall": "dots", "glow": "#C9BBA4", "wall_top": "#F6F1E7", "wall_bottom": "#EDE5D6",
        "panel": "#FFFDF8", "panel_alpha": 0.92, "rim": None, "border": "#D8CDBB",
        "text": "#2B241B", "muted": "#7A6D5C", "accent": "#C0532E", "accent_text": "#FFFFFF",
        "ok": "#3F7D45", "warn": "#9A5B00", "bad": "#B3261E", "track": "#E3D9C8", "radius": 10,
    },
    "neon": {
        "label": "Neon", "about": "Hot pink lines and cyan on deep purple",
        "layout": "roomy", "wall": "grid", "glow": "#7A2D9C", "wall_top": "#170A30", "wall_bottom": "#07031A",
        "panel": "#24104A", "panel_alpha": 0.78, "rim": "#FF5BE1", "border": None,
        "text": "#F7EEFF", "muted": "#BBA3E0", "accent": "#22E4FF", "accent_text": "#04121A",
        "ok": "#3DFFB0", "warn": "#FFD23F", "bad": "#FF4F7B", "track": "#34205E", "radius": 10,
        "icons": "full", "sound_style": "retro",
    },
    "sunset": {
        "label": "Sunset", "about": "Huge numbers on a warm orange to plum sky",
        "layout": "big", "wall_top": "#E8733F", "wall_bottom": "#4A1850",
        "panel": "#000000", "panel_alpha": 0.30, "rim": None, "border": None,
        "text": "#FFFFFF", "muted": "#FFE2D2", "accent": "#FFE36E", "accent_text": "#2A1400",
        "ok": "#B8FFB0", "warn": "#FFE36E", "bad": "#FF4D6D", "track": "#6E2C55", "radius": 16,
        "sound_style": "chime",
    },
    "carbon": {
        "label": "Carbon", "about": "Every number at once, amber on carbon grey",
        "layout": "dense", "wall": "stripes", "glow": "#30343B", "wall_top": "#17191C", "wall_bottom": "#101113",
        "panel": "#202327", "panel_alpha": 1.0, "rim": None, "border": "#353A41",
        "text": "#F0F2F5", "muted": "#8F96A0", "accent": "#FF9F0A", "accent_text": "#1A1000",
        "ok": "#30D158", "warn": "#FFD60A", "bad": "#FF453A", "track": "#2D3137", "radius": 4,
        "icons": "full", "sound_style": "bright",
    },
    "contrast": {
        "label": "High contrast", "about": "Black, white and yellow with larger text",
        "layout": "roomy", "text_size": "large", "wall_top": "#000000", "wall_bottom": "#000000",
        "panel": "#000000", "panel_alpha": 1.0, "rim": None, "border": "#FFFFFF",
        "text": "#FFFFFF", "muted": "#FFFFFF", "accent": "#FFE600", "accent_text": "#000000",
        "ok": "#00FF7F", "warn": "#FFE600", "bad": "#FF4D4D", "track": "#5C5C5C", "radius": 8,
    },
}
BUILTIN.update(_NEW)
for _look in BUILTIN.values():
    _look.setdefault("wall", "gradient")
    _look.setdefault("glow", None)
    _look.setdefault("glow2", None)
    _look.setdefault("text_size", "normal")
    _look.setdefault("icons", "nav")
    _look.setdefault("motion", "on")
    _look.setdefault("sound_style", "soft")
MATERIALS = ("glass", "solid", "flat")
for _key, _mat in (("enhanced", "glass"), ("glass", "glass"), ("halo", "glass"), ("neon", "glass"), ("sunset", "glass"),
                   ("daylight", "glass"), ("aurora", "glass"), ("big", "solid"), ("night", "solid"),
                   ("workshop", "solid"), ("carbon", "solid"), ("paper", "solid"), ("blueprint", "solid"),
                   ("contrast", "flat")):
    BUILTIN[_key]["material"] = _mat
BUILTIN["contrast"]["icons"] = "off"      # large text needs the whole tab for its word
BUILTIN["night"]["motion"] = "off"        # nothing moving in a dark bedroom
BUILTIN["night"]["sound_style"] = "soft"
BUILTIN["blueprint"]["sound_style"] = "retro"
BUILTIN["workshop"]["sound_style"] = "bright"
TIERS = {"enhanced": "enhanced", "glass": "preset", "big": "preset", "workshop": "preset", "daylight": "preset"}
for _key, _look in BUILTIN.items():
    _look["tier"] = TIERS.get(_key, "new")
TIER_ORDER = ("enhanced", "preset", "new", "yours")
TIER_WORDS = {"enhanced": "Enhanced", "preset": "Preset", "new": "New", "yours": "Yours"}
ORDER = ["enhanced", "glass", "halo", "neon", "sunset", "big", "night", "workshop", "carbon", "daylight", "paper",
         "contrast"]
# Looks taken out of the picker because another look does the same job better. A screen set to one of these shows
# the look it points to; the old definitions stay so a mix or a home-made look built from them still works.
RETIRED = {"aurora": "glass", "blueprint": "workshop"}
COLOUR_KEYS = ("wall_top", "wall_bottom", "panel", "rim", "border", "text", "muted", "accent", "accent_text",
               "ok", "warn", "bad", "track", "glow", "glow2")
WALLS = ("gradient", "glow", "grid", "dots", "stripes", "waves")
ICONS = ("full", "nav", "off")
MOTION = ("on", "off")
SOUND_STYLES = ("soft", "bright", "retro", "chime", "wood")
TEXT_SIZES = ("normal", "large")


def _valid_colour(v):
    s = str(v or "")
    return v is None or (len(s) == 7 and s[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in s[1:]))


MAX_CUSTOM = 12
LAYOUTS = ("roomy", "big", "dense", "focus")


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
    if data.get("wall") in WALLS:
        look["wall"] = data["wall"]
    if data.get("text_size") in TEXT_SIZES:
        look["text_size"] = data["text_size"]
    if data.get("icons") in ICONS:
        look["icons"] = data["icons"]
    if data.get("material") in MATERIALS:
        look["material"] = data["material"]
    if data.get("motion") in MOTION:
        look["motion"] = data["motion"]
    if data.get("sound_style") in SOUND_STYLES:
        look["sound_style"] = data["sound_style"]
    if isinstance(data.get("sounds"), dict):
        from .sound import EVENTS, clean_tune
        tunes = {e: clean_tune(data["sounds"].get(e)) for e in EVENTS if e != "test"}
        tunes = {e: [list(n) for n in t] for e, t in tunes.items() if t}
        if tunes:
            look["sounds"] = tunes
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
    look["tier"] = "yours"
    made = data.get("made_with")
    look["made_with"] = made if made in ("ai", "maker", "mix") else "maker"
    return look


MIX_PARTS = {
    "layout": ("layout", "text_size", "radius"),
    "colours": COLOUR_KEYS[:13] + ("panel_alpha", "material"),
    "wall": ("wall", "glow", "glow2"),     # the pattern only: the wall's own colours go with the text colours
    "extras": ("icons", "motion", "sound_style", "sounds"),
}


def mix(all_looks, picks, label=None):
    """A new look made of parts of others: picks maps 'layout', 'colours', 'wall' and 'extras' to look keys.
    Returns the data to save as a .json file; clean() checks it again when it loads."""
    data = {"base": "glass", "made_with": "mix"}
    names = []
    for part in ("colours", "layout", "wall", "extras"):
        src = all_looks.get(picks.get(part)) or all_looks["glass"]
        if src.get("base") in BUILTIN and part == "colours":
            data["base"] = src["base"]
        elif picks.get(part) in BUILTIN and part == "colours":
            data["base"] = picks[part]
        for k in MIX_PARTS[part]:
            if k in src:
                data[k] = src[k]
        if src["label"] not in names:
            names.append(src["label"])
    joined = " + ".join(names)
    data["label"] = (label or (joined if len(joined) <= 24 else names[0] + " mix"))[:24]
    data["about"] = ("Mixed from " + ", ".join(names))[:60]
    return data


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
