"""
Whole looks for the printer screen. A look is more than colours: it also picks the layout.

  enhanced  the plain dark printer screen, smoother: solid graphite cards, one blue highlight, icons on every button
  glass     the default: a dark blue-teal wall with soft light, see-through panels and a mint highlight
  halo      one big progress ring you can read from the door, on a warm ember wall with an orange highlight
  big       Big and simple: huge numbers, two big buttons per row, yellow on black, read from across the room
  night     dim amber on black, for a printer in a bedroom
  workshop  dense: all four heads with targets, speed and layer at a glance, amber on warm charcoal stripes
  daylight  light panels and a deep blue highlight for a bright room or a window behind the printer
  paper     warm off-white with a dot grid and ink-blue highlight, like a notebook
  contrast  black, white and yellow with larger text, the easiest to read

How the colours are made: each look is one tinted grey scale (wall, cards, borders, words), one highlight colour
and the same three status colours (green ok, amber warning, red problem), worked out in OKLCH so steps look even to
the eye. Words reach at least 7:1 against their card, quieter words 4.5:1, and the highlight 3:1 against the card
(tests/test_screen_colours.py checks every look). Retired looks (aurora, blueprint, neon, sunset, carbon) still open
as the look that replaced them, so an old settings file never breaks.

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
import math
import os

def _oklch(L, C, h):
    """A colour from lightness (0 to 1), chroma and hue in OKLCH, the space where equal lightness looks equally light.
    Chroma is lowered until the colour fits the screen's range, so a scale never clips to a different hue."""
    def rgb(c):
        a, b = c * math.cos(math.radians(h)), c * math.sin(math.radians(h))
        l_ = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
        m_ = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
        s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
        lin = (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
               -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
               -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)
        return [12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055 for v in lin]
    lo, hi = 0.0, C
    out = rgb(C)
    if not all(-1e-4 <= v <= 1 + 1e-4 for v in out):
        for _ in range(24):
            mid = (lo + hi) / 2
            if all(-1e-4 <= v <= 1 + 1e-4 for v in rgb(mid)):
                lo = mid
            else:
                hi = mid
        out = rgb(lo)
    return "#" + "".join("%02X" % int(round(max(0.0, min(1.0, v)) * 255)) for v in out)


def luminance(hex_colour):
    """Relative luminance, as the contrast rules for screens define it."""
    vals = []
    for i in (1, 3, 5):
        c = int(hex_colour[i:i + 2], 16) / 255.0
        vals.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def blend(under, over, alpha):
    """over laid on under at alpha, as the screen draws a see-through panel."""
    return "#" + "".join("%02X" % int(round(int(under[i:i + 2], 16) * (1 - alpha) + int(over[i:i + 2], 16) * alpha))
                         for i in (1, 3, 5))


def _on(accent, dark, light):
    """Text for the highlight: whichever of the look's own near-black and near-white reads better on it."""
    return dark if contrast(accent, dark) >= contrast(accent, light) else light


def _dark(hue, tint, accent, **over):
    """A dark look from one tinted neutral scale and one accent, built the way car and appliance screens are: from
    near-black, with surfaces stepping up in lightness the higher they sit, text at three set strengths and colour
    kept for the one highlight and the three states."""
    n = lambda L, c=tint: _oklch(L, c, hue)
    look = {"wall_top": n(0.215), "wall_bottom": n(0.150), "panel": n(0.265), "border": n(0.355),
            "track": n(0.330), "rim": n(0.560), "text": n(0.965, tint * 0.3), "muted": n(0.760, tint * 0.7),
            "accent": _oklch(*accent),
            "ok": _oklch(0.790, 0.150, 152), "warn": _oklch(0.840, 0.135, 84), "bad": _oklch(0.740, 0.150, 24)}
    look["accent_text"] = _on(look["accent"], n(0.170, tint), n(0.985, tint * 0.3))
    look["danger"] = _oklch(0.555, 0.190, 27)       # fill for Stop and Cancel, with white words
    look.update(over)
    return look


def _light(hue, tint, accent, **over):
    """The same, the other way up, for a bright room: a pale tinted wall, white panels, dark text, deeper states."""
    n = lambda L, c=tint: _oklch(L, c, hue)
    look = {"wall_top": n(0.965), "wall_bottom": n(0.920), "panel": n(0.995, tint * 0.3), "border": n(0.845),
            "track": n(0.885), "rim": "#FFFFFF", "text": n(0.220, tint * 1.5), "muted": n(0.475, tint * 1.5),
            "accent": _oklch(*accent),
            "ok": _oklch(0.520, 0.125, 150), "warn": _oklch(0.535, 0.120, 62), "bad": _oklch(0.520, 0.185, 27)}
    look["accent_text"] = _on(look["accent"], n(0.200, tint), "#FFFFFF")
    look["danger"] = look["bad"]
    look.update(over)
    return look


# Each look is one neutral scale tinted towards a hue, one highlight colour and the three states. Hues in degrees
# round the colour wheel: 25 red, 50 orange, 75 amber, 100 yellow, 150 green, 180 aqua, 235 steel blue, 255 blue.
BUILTIN = {
    "glass": dict(_dark(235, 0.022, (0.840, 0.105, 178), wall_top=_oklch(0.235, 0.030, 238),
                        wall_bottom=_oklch(0.140, 0.018, 250), glow=_oklch(0.340, 0.060, 218),
                        glow2=_oklch(0.270, 0.040, 262), panel=_oklch(0.930, 0.012, 230), rim=_oklch(0.860, 0.030, 220),
                        track=_oklch(0.380, 0.030, 235), bad=_oklch(0.790, 0.125, 22)),
                  label="Glass", about="See-through panels on a deep gradient", layout="roomy", wall="glow",
                  panel_alpha=0.11, border=None, radius=14),
    "big": dict(_dark(260, 0.004, (0.890, 0.170, 98), wall_top="#000000", wall_bottom="#000000",
                      panel=_oklch(0.225, 0.006, 260), border=_oklch(0.380, 0.006, 260), track=_oklch(0.340, 0.006, 260),
                      text=_oklch(0.990, 0.0, 0), muted=_oklch(0.830, 0.004, 260)),
                label="Big and simple", about="Huge numbers you can read from across the room", layout="big",
                panel_alpha=1.0, rim=None, radius=12),
    "workshop": dict(_dark(70, 0.008, (0.810, 0.150, 72), glow=_oklch(0.290, 0.008, 70),
                           muted=_oklch(0.720, 0.012, 75)),
                     label="Workshop", about="Every number at once, amber on charcoal", layout="dense", wall="stripes",
                     panel_alpha=1.0, rim=None, radius=6, icons="full"),
    "daylight": dict(_light(250, 0.012, (0.520, 0.175, 258)),
                     label="Daylight", about="Light and calm for a bright room", layout="roomy",
                     panel_alpha=0.86, radius=14),
}
_NEW = {
    "enhanced": dict(_dark(255, 0.007, (0.700, 0.140, 252), glow=_oklch(0.300, 0.045, 252),
                           glow2=_oklch(0.220, 0.010, 255), panel=_oklch(0.285, 0.008, 255)),
                     label="Enhanced", about="The plain dark printer screen you know, smoother, with moving icons",
                     layout="roomy", wall="glow", panel_alpha=1.0, border=None, radius=12, icons="full",
                     sound_style="soft"),
    "halo": dict(_dark(45, 0.016, (0.765, 0.150, 52), glow=_oklch(0.360, 0.100, 42), glow2=_oklch(0.260, 0.055, 15),
                       panel=_oklch(0.930, 0.015, 50), rim=_oklch(0.850, 0.050, 55), track=_oklch(0.360, 0.030, 40),
                       bad=_oklch(0.790, 0.125, 22)),
                 label="Halo", about="One big progress ring you can read from the door", layout="focus", wall="glow",
                 panel_alpha=0.09, border=None, radius=18),
    "night": dict(_dark(60, 0.020, (0.660, 0.130, 55), wall_top="#000000", wall_bottom="#000000",
                        panel=_oklch(0.150, 0.020, 55), border=_oklch(0.250, 0.035, 55), track=_oklch(0.220, 0.030, 55),
                        text=_oklch(0.760, 0.120, 66), muted=_oklch(0.610, 0.090, 62), ok=_oklch(0.680, 0.100, 118),
                        warn=_oklch(0.720, 0.130, 72), bad=_oklch(0.600, 0.140, 32),
                        danger=_oklch(0.600, 0.140, 32)),
                  label="Night", about="Dim amber on black for a printer in a bedroom", layout="big", wall="gradient",
                  panel_alpha=1.0, rim=None, radius=12),
    "paper": dict(_light(85, 0.022, (0.430, 0.130, 266), glow=_oklch(0.800, 0.030, 80), wall_top=_oklch(0.960, 0.018, 88),
                         wall_bottom=_oklch(0.930, 0.024, 84), panel=_oklch(0.990, 0.008, 90)),
                  label="Paper", about="Warm off-white with a dot grid, like a notebook", layout="roomy", wall="dots",
                  panel_alpha=0.92, rim=None, radius=10),
    "aurora": {
        "label": "Aurora", "about": "Glass panels over a soft teal and violet glow",
        "layout": "roomy", "wall": "glow", "glow": "#2DD4BF", "glow2": "#8B5CF6", "wall_top": "#0E1430",
        "wall_bottom": "#070A18", "panel": "#FFFFFF", "panel_alpha": 0.12, "rim": "#9FE7DE", "border": None,
        "text": "#F2FBFF", "muted": "#A4B8CC", "accent": "#5EEAD4", "accent_text": "#062421",
        "ok": "#6EE7A8", "warn": "#FCD34D", "bad": "#FB7185", "track": "#22304F", "radius": 16,
    },
    "blueprint": {
        "label": "Blueprint", "about": "White lines on drafting blue, every number in rows",
        "layout": "dense", "wall": "grid", "glow": "#5B8FD9", "wall_top": "#123A73", "wall_bottom": "#0D2C5A",
        "panel": "#0B2550", "panel_alpha": 0.82, "rim": None, "border": "#7FA8E6",
        "text": "#F2F7FF", "muted": "#A9C2E8", "accent": "#FFFFFF", "accent_text": "#0D2C5A",
        "ok": "#8DF0B4", "warn": "#FFE08A", "bad": "#FF9A9A", "track": "#284C85", "radius": 2,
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
for _key, _mat in (("enhanced", "solid"), ("glass", "glass"), ("halo", "glass"), ("neon", "glass"), ("sunset", "glass"),
                   ("daylight", "glass"), ("aurora", "glass"), ("big", "solid"), ("night", "solid"),
                   ("workshop", "solid"), ("carbon", "solid"), ("paper", "solid"), ("blueprint", "solid"),
                   ("contrast", "flat")):
    BUILTIN[_key]["material"] = _mat
BUILTIN["contrast"]["danger"] = "#C8102E"   # deep red so Stop keeps white words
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
ORDER = ["enhanced", "glass", "halo", "big", "night", "workshop", "daylight", "paper", "contrast"]
# Looks taken out of the picker because another look does the same job better. A screen set to one of these shows
# the look it points to; the old definitions stay so a mix or a home-made look built from them still works.
RETIRED = {"aurora": "glass", "blueprint": "workshop", "neon": "glass", "sunset": "halo", "carbon": "workshop"}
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
