"""
The look maker for Deja Vu1's screen on the printer (onprinter/dvscreen): design a look, see the real screen drawn with
it, keep it, and put it on the printer.

A look is a small JSON file (colours, a layout, how see-through the panels are, how round the corners are). The
screen reads up to 12 of them from its looks folder, /home/lava/printer_data/config/dejavu1/looks, when it starts and
each time its Settings page opens, so a new look shows there with no restart.

Where a saved look goes:
  - Deja Vu1 running on the printer itself (on_printer.active()): straight into that looks folder.
  - Deja Vu1 on a computer: <data>/screen-looks/, and "Send to the printer" puts a copy in the printer's looks folder
    through Moonraker's file upload (config root), the same way a G-code file is uploaded. No Root Access is needed to
    send a look, only to have the screen installed.

The preview is the screen's own drawing code (sim.preview_png) run here, so what you see is what the printer draws.
Contrast advice is advice: a look with hard-to-read text still saves and sends.
"""

import json
import os
import re
import sys
import threading

import on_printer
import storage

_ONPRINTER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "onprinter")
if _ONPRINTER not in sys.path:
    sys.path.append(_ONPRINTER)

# A copy updated by a version from before 0.20.89 has no onprinter folder until its next update brings it (that
# version's updater skipped the folder). The dashboard must still start, so only the look maker waits for it.
try:
    from dvscreen import looks as screen_looks  # noqa: E402
    from dvscreen import sim as screen_sim  # noqa: E402
except ImportError:
    screen_looks = screen_sim = None
MISSING = ("This copy doesn't have the printer-screen files yet. Open Settings, Version & updates and press "
           "Check for updates, then Install: the update puts them in place")

PRINTER_FOLDER = os.environ.get("DEJAVU_SCREEN_LOOKS", "/home/lava/printer_data/config/dejavu1/looks")
FOLDER = "screen-looks"
MAX = getattr(screen_looks, "MAX_CUSTOM", 12)
# Settings of a look beyond its colours, kept in the file as they are (clean() checks each on the screen too).
EXTRA_KEYS = ("wall", "text_size", "icons", "motion", "sound_style", "made_with")
MAX_BYTES = 16384      # room for a look's own tunes
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
_lock = threading.Lock()
SCENES = [("home-printing", "Printing"), ("home-idle", "Waiting"), ("pause-card", "Paused for you"),
          ("error", "An error"), ("files", "Files"), ("controls", "Controls"), ("settings", "Settings")]
NAMES = {"wall_top": "Background, top", "wall_bottom": "Background, bottom", "panel": "Panels", "rim": "Panel edge light",
         "border": "Panel border", "text": "Text", "muted": "Quiet text", "accent": "Highlight",
         "accent_text": "Text on the highlight", "ok": "Good", "warn": "Needs a look", "bad": "Problem",
         "track": "Bars and tracks"}


def _need():
    if screen_looks is None or screen_sim is None:
        raise ValueError(MISSING)


def folder():
    return PRINTER_FOLDER if on_printer.active() else os.path.join(storage.DATA_DIR, FOLDER)


def where():
    return "printer" if on_printer.active() else "computer"


def _slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")[:32].strip("-")
    return s or "my-look"


def _file_for(look_id):
    if not isinstance(look_id, str) or not _ID.match(look_id):
        raise ValueError("That look's name isn't one Deja Vu1 made")
    return os.path.join(folder(), look_id + ".json")


def mine():
    """The looks saved here, newest name order, each checked the way the screen checks it."""
    _need()
    found = screen_looks.load_custom(folder())
    return [{"id": key[len("custom-"):], "look": look} for key, look in found.items()]


def catalogue():
    _need()
    builtin = [{"id": key, "look": dict(screen_looks.BUILTIN[key], base=key)} for key in screen_looks.ORDER]
    return {"builtin": builtin, "mine": mine(), "where": where(), "max": MAX, "keys": list(screen_looks.COLOUR_KEYS),
            "names": NAMES, "scenes": [{"id": i, "label": label} for i, label in SCENES], "layouts": list(screen_looks.LAYOUTS),
            "options": {"wall": list(screen_looks.WALLS), "icons": list(screen_looks.ICONS),
                        "text_size": list(screen_looks.TEXT_SIZES), "motion": list(screen_looks.MOTION),
                        "sound_style": list(screen_looks.SOUND_STYLES)},
            "tiers": dict(screen_looks.TIER_WORDS)}


def preview(look, scene="home-printing"):
    """PNG bytes of the printer's screen drawn with `look` (not saved anywhere)."""
    _need()
    return screen_sim.preview_png(look if isinstance(look, dict) else {}, str(scene or ""))


# -- contrast advice (WCAG relative luminance); never stops a save --------------------------------------------------

def _lum(hex_colour):
    rgb = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _ratio(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _blend(under, over, alpha):
    u = [int(under[i:i + 2], 16) for i in (1, 3, 5)]
    o = [int(over[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * alpha) for x, y in zip(u, o))


def advice(look):
    """Plain-word notes on text that may be hard to read on the printer's small screen. Advice only."""
    _need()
    lk = screen_looks.clean(look)
    panel = _blend(lk["wall_top"], lk["panel"], float(lk["panel_alpha"]))
    pairs = [("text-panel", "text", panel, "The text", "the panels", 4.5),
             ("muted-panel", "muted", panel, "The quiet text", "the panels", 3.0),
             ("accent-text", "accent_text", lk["accent"], "The text on the highlight", "the highlight", 4.5),
             ("text-background", "text", lk["wall_bottom"], "The text", "the background", 4.5)]
    notes = []
    for note_id, key, under, who, on, want in pairs:
        r = _ratio(lk[key], under)
        if round(r, 1) < want:
            notes.append({"id": note_id, "key": key, "ratio": round(r, 1), "want": want,
                          "text": "%s may be hard to read on %s (contrast %.1f to 1; %.1f or more reads well)."
                                  % (who, on, r, want)})
    return notes


# -- keeping and sending --------------------------------------------------------------------------------------------

def _file_body(look):
    _need()
    lk = screen_looks.clean(look)
    body = {"base": lk["base"], "label": lk["label"], "about": lk["about"], "layout": lk["layout"],
            "panel_alpha": lk["panel_alpha"], "radius": lk["radius"]}
    body.update({k: lk[k] for k in screen_looks.COLOUR_KEYS})
    body.update({k: lk[k] for k in EXTRA_KEYS if k in lk})
    if lk.get("sounds"):
        body["sounds"] = lk["sounds"]
    data = (json.dumps(body, indent=1) + "\n").encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError("That look is too big to keep")
    return lk, data


def save(look, look_id=None):
    """Keep a look. With look_id it replaces that look; without, it gets a new name from its label."""
    lk, data = _file_body(look)
    with _lock:
        os.makedirs(folder(), exist_ok=True)
        existing = {e["id"] for e in mine()}
        if look_id:
            path = _file_for(look_id)
            if look_id not in existing and len(existing) >= MAX:
                raise ValueError("The screen shows %d looks of your own at most. Delete one to keep this one" % MAX)
        else:
            if len(existing) >= MAX:
                raise ValueError("The screen shows %d looks of your own at most. Delete one to keep this one" % MAX)
            base = _slug(lk["label"])
            look_id, n = base, 2
            while look_id in existing:
                look_id = "%s-%d" % (base[:28], n)
                n += 1
            path = _file_for(look_id)
        tmp = path + ".part"
        with open(tmp, "wb") as fh:
            fh.write(data)
        os.replace(tmp, path)
    return {"id": look_id, "look": lk, "where": where(), "advice": advice(lk)}


def delete(look_id):
    path = _file_for(look_id)
    with _lock:
        if not os.path.exists(path):
            raise ValueError("That look was already deleted")
        os.remove(path)
    return {"deleted": look_id}


def file_for_printer(look_id):
    """(file name, bytes) of a kept look, ready to send to the printer's looks folder."""
    path = _file_for(look_id)
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        raise ValueError("That look isn't saved here any more") from None
    return look_id + ".json", _file_body(data)[1]



def check_printer_name(name):
    if not (isinstance(name, str) and name.endswith(".json") and _ID.match(name[:-5])):
        raise ValueError("That isn't a look file Deja Vu1 put on the printer")
    return name
