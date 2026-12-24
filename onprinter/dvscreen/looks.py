"""
Whole looks for the printer screen. A look is more than colours: it also picks the layout.

Every look shares ONE colour set, so the screen reads the same whatever look is on: neutral greys for walls, cards,
borders and words, one light green for the highlight and for "fine", amber for "needs a look" and a light red for
"stop" or a problem. A look changes the layout, the material and how bright the greys sit, never what a colour means.

  enhanced  the default: the plain dark printer screen, smoother, with solid graphite cards and icons on every button
  glass     frosted panels over a graphite wall with a faint green and slate light behind them
  halo      one big progress ring you can read from the door
  big       Big and simple: huge numbers and two big buttons per row, on black
  workshop  dense: all four heads with targets, speed and layer at a glance
  daylight  the same colours on white cards, for a bright room or a window behind the printer
  night     dimmed greys on black with nothing moving, for a printer in a bedroom
  contrast  black and white with larger text and the brightest green, the easiest to read

How the colours are made: palette() builds four versions of the one set (dark, light, night and high contrast) in
OKLCH, where equal lightness looks equally light. The greys carry a hint of cool tint; the green, amber and red keep
the same hue in every version and only move in lightness, lighter on dark cards and deeper on white ones. Words reach
at least 7:1 against their card, quieter words 4.5:1, the status colours 4.5:1 and the highlight 3:1
(tests/test_screen_colours.py checks every look). Retired looks (aurora, blueprint, neon, sunset, carbon, paper, workshop) still
open as the look that replaced them, so an old settings file never breaks.

Each look also picks a material for its panels: glass (the wall shows through, blurred and bent at the edges, with
a lit top edge and a soft shadow), solid (an opaque card with a shadow) or flat (plain fills, the clearest to read).

Besides colours, a look picks a layout (roomy, big, dense, focus or gauges), a wall (gradient, glow, grid, dots, stripes or waves, drawn in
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
    return "#" + "".join(
        "%02X" % int(round(int(under[i:i + 2], 16) * (1 - alpha) + int(over[i:i + 2], 16) * alpha))
        for i in (1, 3, 5))


def _on(accent, dark, light):
    """Text for the highlight: whichever of the look's own near-black and near-white reads better on it."""
    return dark if contrast(accent, dark) >= contrast(accent, light) else light


# One colour set for every look. Every screen uses the same black, the same greys and the same three working
# colours, so green always means go or done, red always means stop or a problem and amber always means wait or
# careful. Looks change the layout, the size of the words and the panels, never what a colour means. The light,
# night and high-contrast sets are the same colours tuned for a bright room, a dark bedroom and weaker eyesight.
# a grey with the faintest cool cast, the way phone and car screens do it
GREY_HUE, GREY_TINT = 260, 0.005
GREEN_HUE, RED_HUE, AMBER_HUE = 150, 24, 78


def _grey(L, c=GREY_TINT):
    return _oklch(L, c, GREY_HUE)


def palette(kind="dark"):
    """The shared colours for one of the four sets: dark (the default), light, night or contrast."""
    if kind == "light":
        p = {
            "wall_top": _grey(0.955),
            "wall_bottom": _grey(0.955),
            "panel": "#FFFFFF",
            "track": _grey(0.905),
            "border": _grey(0.875),
            "rim": None,
            "text": _grey(0.205, 0.008),
            "muted": _grey(0.470, 0.010),
            "accent": _oklch(0.560, 0.150, GREEN_HUE),
            "ok": _oklch(0.540, 0.140, GREEN_HUE),
            "warn": _oklch(0.555, 0.125, 62),
            "bad": _oklch(0.560, 0.190, RED_HUE),
        }
    elif kind == "night":
        p = {
            "wall_top": "#000000", "wall_bottom": "#000000", "panel": _grey(0.165),
            "track": _grey(0.235), "border": _grey(0.255), "rim": None, "text": _grey(0.800),
            "muted": _grey(0.620), "accent": _oklch(0.680, 0.120, GREEN_HUE),
            "ok": _oklch(0.680, 0.120, GREEN_HUE), "warn": _oklch(0.700, 0.110, AMBER_HUE),
            "bad": _oklch(0.640, 0.130, RED_HUE)
        }
    elif kind == "contrast":
        p = {
            "wall_top": "#000000", "wall_bottom": "#000000", "panel": "#000000",
            "track": _grey(0.420), "border": "#FFFFFF", "rim": None, "text": "#FFFFFF",
            "muted": "#FFFFFF", "accent": _oklch(0.880, 0.180,
                                                 GREEN_HUE), "ok": _oklch(0.880, 0.180, GREEN_HUE),
            "warn": _oklch(0.900, 0.160, AMBER_HUE), "bad": _oklch(0.780, 0.160, RED_HUE)
        }
    else:
        p = {
            "wall_top": _grey(0.140), "wall_bottom": _grey(0.140), "panel": _grey(0.220),
            "track": _grey(0.300), "border": _grey(0.330), "rim": None, "text": _grey(0.970, 0.002),
            "muted": _grey(0.735), "accent": _oklch(0.820, 0.160, GREEN_HUE),
            "ok": _oklch(0.820, 0.160, GREEN_HUE), "warn": _oklch(0.840, 0.140, AMBER_HUE),
            "bad": _oklch(0.720, 0.165, RED_HUE)
        }
    near_black = p["wall_bottom"] if luminance(p["wall_bottom"]) < 0.05 else _grey(0.150)
    p["accent_text"] = _on(p["accent"], near_black, "#FFFFFF")
    # Stop and Cancel: the soft red, with whichever words read better on it
    p["danger"] = p["bad"]
    p["glow"] = None
    p["glow2"] = None
    return p


def _look(kind, **extra):
    look = palette(kind)
    look.update(extra)
    return look


BUILTIN = {
    "big": _look(
        "dark",
        label="Big and simple",
        about="Huge numbers you can read from across the room",
        layout="big",
        wall_top=_grey(0.100),
        wall_bottom=_grey(0.100),
        panel_alpha=1.0,
        rim=None,
        radius=14,
    ),
    "workshop": _look(
        "dark",
        label="Workshop",
        about="Every number at once, packed tight",
        layout="dense",
        panel_alpha=1.0,
        rim=None,
        radius=8,
        icons="full",
    ),
    "daylight": _look(
        "light",
        label="Light",
        about="The same colours on white, for a bright room",
        layout="stock",
        panel_alpha=1.0,
        radius=14,
        icons="full",
    ),
}
_NEW = {
    "enhanced": _look(
        "dark",
        label="Enhanced",
        about="The printer screen you know, cleaner and smoother",
        layout="stock",
        panel_alpha=1.0,
        border=None,
        radius=14,
        icons="full",
        sound_style="soft",
    ),
    "dots": _look(
        "dark",
        label="Dots",
        about="Outlined cards on a quiet dot field that pulls toward your finger",
        layout="stock",
        wall="dots",
        panel_alpha=0.0,
        radius=14,
        icons="full",
        sound_style="soft",
    ),
    "timer": _look(
        "dark",
        label="Timer",
        about="An oven clock: big rolling digits for the time, or the time left",
        layout="timer",
        panel_alpha=1.0,
        radius=14,
        icons="full",
        sound_style="soft",
    ),
    "twin": _look(
        "dark",
        label="Twin",
        about="The printer itself on Home: its head moves and the print grows as it prints",
        layout="twin",
        panel_alpha=1.0,
        radius=14,
        icons="full",
        sound_style="soft",
    ),
    "dashboard": _look(
        "dark",
        label="Dashboard",
        about="Dials like a car's for progress, nozzle and bed",
        layout="gauges",
        panel_alpha=1.0,
        rim=None,
        border=None,
        radius=12,
        icons="full",
    ),
    "halo": _look(
        "dark",
        label="Halo",
        about="One big progress ring you can read from the door",
        layout="focus",
        panel_alpha=1.0,
        border=None,
        radius=18,
    ),
    "night": _look(
        "night",
        label="Night",
        about="Dimmed, with nothing moving, for a printer in a bedroom",
        layout="stock",
        panel_alpha=1.0,
        rim=None,
        radius=14,
        icons="full",
    ),
    "paper": _look(
        "light",
        label="Paper",
        about="Light with a quiet dot grid",
        layout="roomy",
        wall="dots",
        glow=_grey(0.800),
        panel_alpha=1.0,
        rim=None,
        radius=12,
    ),
    "aurora": {
        "label": "Aurora",
        "about": "Glass panels over a soft teal and violet glow",
        "layout": "roomy",
        "wall": "glow",
        "glow": "#2DD4BF",
        "glow2": "#8B5CF6",
        "wall_top": "#0E1430",
        "wall_bottom": "#070A18",
        "panel": "#FFFFFF",
        "panel_alpha": 0.12,
        "rim": "#9FE7DE",
        "border": None,
        "text": "#F2FBFF",
        "muted": "#A4B8CC",
        "accent": "#5EEAD4",
        "accent_text": "#062421",
        "ok": "#6EE7A8",
        "warn": "#FCD34D",
        "bad": "#FB7185",
        "track": "#22304F",
        "radius": 16,
    },
    "blueprint": {
        "label": "Blueprint",
        "about": "White lines on drafting blue, every number in rows",
        "layout": "dense",
        "wall": "grid",
        "glow": "#5B8FD9",
        "wall_top": "#123A73",
        "wall_bottom": "#0D2C5A",
        "panel": "#0B2550",
        "panel_alpha": 0.82,
        "rim": None,
        "border": "#7FA8E6",
        "text": "#F2F7FF",
        "muted": "#A9C2E8",
        "accent": "#FFFFFF",
        "accent_text": "#0D2C5A",
        "ok": "#8DF0B4",
        "warn": "#FFE08A",
        "bad": "#FF9A9A",
        "track": "#284C85",
        "radius": 2,
    },
    "neon": {
        "label": "Neon",
        "about": "Hot pink lines and cyan on deep purple",
        "layout": "roomy",
        "wall": "grid",
        "glow": "#7A2D9C",
        "wall_top": "#170A30",
        "wall_bottom": "#07031A",
        "panel": "#24104A",
        "panel_alpha": 0.78,
        "rim": "#FF5BE1",
        "border": None,
        "text": "#F7EEFF",
        "muted": "#BBA3E0",
        "accent": "#22E4FF",
        "accent_text": "#04121A",
        "ok": "#3DFFB0",
        "warn": "#FFD23F",
        "bad": "#FF4F7B",
        "track": "#34205E",
        "radius": 10,
        "icons": "full",
        "sound_style": "retro",
    },
    "sunset": {
        "label": "Sunset",
        "about": "Huge numbers on a warm orange to plum sky",
        "layout": "big",
        "wall_top": "#E8733F",
        "wall_bottom": "#4A1850",
        "panel": "#000000",
        "panel_alpha": 0.30,
        "rim": None,
        "border": None,
        "text": "#FFFFFF",
        "muted": "#FFE2D2",
        "accent": "#FFE36E",
        "accent_text": "#2A1400",
        "ok": "#B8FFB0",
        "warn": "#FFE36E",
        "bad": "#FF4D6D",
        "track": "#6E2C55",
        "radius": 16,
        "sound_style": "chime",
    },
    "carbon": {
        "label": "Carbon",
        "about": "Every number at once, amber on carbon grey",
        "layout": "dense",
        "wall": "stripes",
        "glow": "#30343B",
        "wall_top": "#17191C",
        "wall_bottom": "#101113",
        "panel": "#202327",
        "panel_alpha": 1.0,
        "rim": None,
        "border": "#353A41",
        "text": "#F0F2F5",
        "muted": "#8F96A0",
        "accent": "#FF9F0A",
        "accent_text": "#1A1000",
        "ok": "#30D158",
        "warn": "#FFD60A",
        "bad": "#FF453A",
        "track": "#2D3137",
        "radius": 4,
        "icons": "full",
        "sound_style": "bright",
    },
    "contrast": _look(
        "contrast",
        label="High contrast",
        about="Black and white with larger words",
        layout="stock",
        text_size="large",
        panel_alpha=1.0,
        radius=10,
    ),
}
BUILTIN.update(_NEW)
BUILTIN["glass"] = dict(BUILTIN["enhanced"], label="Glass", about="Retired: opens Enhanced")
for _look in BUILTIN.values():
    _look.setdefault("wall", "gradient")
    _look.setdefault("glow", None)
    _look.setdefault("glow2", None)
    _look.setdefault("text_size", "normal")
    _look.setdefault("icons", "nav")
    _look.setdefault("motion", "on")
    _look.setdefault("sound_style", "soft")
MATERIALS = ("glass", "solid", "flat")
for _key, _mat in (("enhanced", "solid"), ("dashboard", "solid"), ("halo", "solid"),
                   ("neon", "solid"), ("sunset", "solid"), ("daylight", "solid"),
                   ("aurora", "solid"), ("big", "solid"), ("night", "solid"), ("workshop", "solid"),
                   ("carbon", "solid"), ("paper", "solid"), ("blueprint", "solid"), ("contrast",
                                                                                     "flat")):
    BUILTIN[_key]["material"] = _mat
# the stock layout is icons first; the large text has its own room
BUILTIN["contrast"]["icons"] = "full"
BUILTIN["night"]["motion"] = "off"        # nothing moving in a dark bedroom
BUILTIN["night"]["sound_style"] = "soft"
BUILTIN["blueprint"]["sound_style"] = "retro"
BUILTIN["workshop"]["sound_style"] = "bright"
for _look in BUILTIN.values():
    # One flat surface everywhere: cards are plain fills on a plain wall, with no shading, glow or frosted glass.
    _look["material"], _look["rim"] = "flat", None
    if _look.get("wall") in (None, "gradient", "glow", "waves", "twin"):
        _look["wall"], _look["wall_bottom"] = "gradient", _look["wall_top"]
TIERS = {"enhanced": "enhanced", "big": "preset", "daylight": "preset"}
for _key, _look in BUILTIN.items():
    _look["tier"] = TIERS.get(_key, "new")
TIER_ORDER = ("enhanced", "preset", "new", "yours")
TIER_WORDS = {"enhanced": "Enhanced", "preset": "Preset", "new": "New", "yours": "Yours"}
ORDER = [
    "enhanced", "dots", "timer", "twin", "dashboard", "halo", "big", "daylight", "night", "contrast"
]
# Looks taken out of the picker because another look does the same job better. A screen set to one of these shows
# the look it points to; the old definitions stay so a mix or a home-made look built from them still works.
RETIRED = {
    "glass": "enhanced", "aurora": "enhanced", "blueprint": "enhanced", "neon": "enhanced",
    "sunset": "halo", "carbon": "enhanced", "paper": "daylight", "workshop": "enhanced"
}
COLOUR_KEYS = ("wall_top", "wall_bottom", "panel", "rim", "border", "text", "muted", "accent",
               "accent_text", "ok", "warn", "bad", "track", "glow", "glow2")
# glow and waves stay valid but draw plain
WALLS = ("gradient", "glow", "grid", "dots", "stripes", "waves")
ICONS = ("full", "nav", "off")
MOTION = ("on", "off")
SOUND_STYLES = ("soft", "bright", "retro", "chime", "wood", "toy")
TEXT_SIZES = ("normal", "large")


def _valid_colour(v):
    s = str(v or "")
    return (v is None
            or (len(s) == 7 and s[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in s[1:])))


MAX_CUSTOM = 12
LAYOUTS = ("roomy", "big", "dense", "focus", "gauges", "stock", "timer", "twin")
# the ones that use the stock screen's shell: status bar, back arrow, tabs
STOCK_LAYOUTS = ("stock", "timer", "twin")


def clean(data, fallback_label="My look"):
    """A look someone made, checked key by key: a bad value falls back to the base look's, never a crash."""
    if not isinstance(data, dict):
        data = {}
    base_name = data.get("base") if data.get("base") in BUILTIN else "enhanced"
    look = dict(BUILTIN[base_name])
    for k in COLOUR_KEYS:
        if k in data and _valid_colour(data[k]):
            look[k] = data[k].upper() if data[k] else None
    if data.get("layout") in LAYOUTS:
        look["layout"] = data["layout"]
    if data.get("wall") in WALLS:
        look["wall"] = data["wall"] if data["wall"] not in ("glow", "waves") else "gradient"
    if data.get("text_size") in TEXT_SIZES:
        look["text_size"] = data["text_size"]
    if data.get("icons") in ICONS:
        look["icons"] = data["icons"]
    if data.get("material") in MATERIALS:
        # glass and solid panels are retired: every panel is a plain card
        look["material"] = "flat"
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
        look["panel_alpha"] = round(
            max(0.0, min(1.0, float(data.get("panel_alpha", look["panel_alpha"])))), 2)
    except (TypeError, ValueError):
        pass
    try:
        look["radius"] = int(max(0, min(24, int(data.get("radius", look["radius"])))))
    except (TypeError, ValueError):
        pass
    look["label"] = (" ".join(str(data.get("label") or fallback_label).split())[:24]
                     or fallback_label)
    look["about"] = " ".join(str(data.get("about") or "Your own look").split())[:60]
    look["base"] = base_name
    look["tier"] = "yours"
    made = data.get("made_with")
    look["made_with"] = made if made in ("ai", "maker", "mix") else "maker"
    return look


MIX_PARTS = {
    "layout": ("layout", "text_size", "radius"),
    "colours": COLOUR_KEYS[:13] + ("panel_alpha", "material"),
    # the pattern only: the wall's own colours go with the text colours
    "wall": ("wall", "glow", "glow2"),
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
