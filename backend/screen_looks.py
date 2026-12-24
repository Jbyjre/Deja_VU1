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
MISSING = (
    "This copy doesn't have the printer-screen files yet. Open Settings, Version & updates and "
    "press Check for updates, then Install: the update puts them in place")

PRINTER_FOLDER = os.environ.get("DEJAVU_SCREEN_LOOKS",
                                "/home/lava/printer_data/config/dejavu1/looks")
FOLDER = "screen-looks"
MAX = getattr(screen_looks, "MAX_CUSTOM", 12)
# Settings of a look beyond its colours, kept in the file as they are (clean() checks each on the screen too).
EXTRA_KEYS = ("wall", "text_size", "icons", "motion", "sound_style", "made_with")
MAX_BYTES = 16384      # room for a look's own tunes
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
_lock = threading.Lock()
SCENES = [("home-printing", "Printing"), ("home-idle", "Waiting"), ("pause-card", "Paused for you"),
          ("error", "An error"), ("files", "Files"), ("controls", "Controls"),
          ("settings", "Settings")]
NAMES = {
    "wall_top": "Background, top", "wall_bottom": "Background, bottom", "panel": "Panels",
    "rim": "Panel edge light", "border": "Panel border", "text": "Text", "muted": "Quiet text",
    "accent": "Highlight", "accent_text": "Text on the highlight", "ok": "Good",
    "warn": "Needs a look", "bad": "Problem", "track": "Bars and tracks"
}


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
    builtin = [{"id": key, "look": dict(screen_looks.BUILTIN[key], base=key)}
               for key in screen_looks.ORDER]
    return {
        "builtin": builtin, "mine": mine(), "where": where(), "max": MAX,
        "keys": list(screen_looks.COLOUR_KEYS), "names": NAMES,
        "scenes": [{"id": i, "label": label} for i, label in SCENES],
        "layouts": list(screen_looks.LAYOUTS), "options": {
            "wall": list(screen_looks.WALLS), "icons": list(screen_looks.ICONS),
            "text_size": list(screen_looks.TEXT_SIZES), "motion": list(screen_looks.MOTION),
            "sound_style": list(screen_looks.SOUND_STYLES)
        }, "tiers": dict(screen_looks.TIER_WORDS)
    }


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
             ("accent-text", "accent_text", lk["accent"], "The text on the highlight",
              "the highlight", 4.5),
             ("text-background", "text", lk["wall_bottom"], "The text", "the background", 4.5)]
    notes = []
    for note_id, key, under, who, on, want in pairs:
        r = _ratio(lk[key], under)
        if round(r, 1) < want:
            notes.append({
                "id": note_id, "key": key, "ratio": round(r, 1), "want": want,
                "text": "%s may be hard to read on %s (contrast %.1f to 1; %.1f or more reads "
                        "well)."
                % (who, on, r, want)
            })
    return notes


# -- reading what a person's own AI wrote ----------------------------------------------------------------------------

MAX_PASTE = 60000
_SMART = {"\u201c": '"', "\u201d": '"', "\u201e": '"', "\u2018": "'", "\u2019": "'", "\u00a0": " "}
# Read with getattr: a copy that an old updater left without onprinter/ must still start (it says MISSING instead).
_KNOWN = set(("base", "label", "about", "layout", "panel_alpha", "radius", "material", "sounds")
             + tuple(getattr(screen_looks, "COLOUR_KEYS", ())) + EXTRA_KEYS)
_CHOICES = {
    key: getattr(screen_looks, name, ())
    for key, name in (("layout", "LAYOUTS"), ("wall", "WALLS"), ("text_size", "TEXT_SIZES"),
                      ("icons", "ICONS"), ("motion", "MOTION"), ("sound_style", "SOUND_STYLES"))
}


def _first_object(text):
    """The first {...} in text, found by counting braces outside of quoted words, so words after it cannot spoil it.
    A reply that stops before its last brace gives everything from the first one."""
    start = text.find("{")
    if start < 0:
        return None
    depth, quoted, skip = 0, False, False
    for i in range(start, len(text)):
        c = text[i]
        if skip:
            skip = False
        elif quoted:
            if c == "\\":
                skip = True
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return text[start:]


def _mend(text):
    """Small typing slips an AI makes: curly quotes, a comma before a closing brace, // lines, a missing closing brace."""
    out = "".join(_SMART.get(c, c) for c in text)
    out = re.sub(r"(?m)^\s*//.*$", "", out)
    out = re.sub(r",\s*([}\]])", r"\1", out)
    out = re.sub(r"(?<![\w\"])'([^'\"]*)'(?=\s*[:,}\]])", r'"\1"', out)
    out += "}" * max(0, out.count("{") - out.count("}"))
    return out


def _as_hex(value):
    """#abc, abc, #AABBCC, aabbcc and rgb(1, 2, 3) become #AABBCC; anything else is None."""
    v = str(value).strip()
    m = re.fullmatch(
        r"rgba?\(\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*(?:[,/]\s*[\d.]+\s*)?\)", v,
        re.I)
    if m and all(int(g) <= 255 for g in m.groups()):
        return "#%02X%02X%02X" % tuple(int(g) for g in m.groups())
    v = v.lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{3}", v):
        v = "".join(c * 2 for c in v)
    if re.fullmatch(r"[0-9a-fA-F]{6}", v):
        return "#" + v.upper()
    return None


def _note(notes, note_id, text, **args):
    notes.append({"id": note_id, "text": text, "args": args})


def read_pasted(text, source="paste"):
    """A look as a person's own AI wrote it, read forgivingly. The AI may wrap it in chat words or a code fence, use
    curly quotes, leave a comma at the end or write a colour as abc. Whatever is not a look setting is left out, every
    value is checked the way the screen checks it, and each change is told in plain words. Nothing here is saved.
    A pasted look is marked as made with the person's AI; a file keeps the mark it carries.
    Returns {look, notes, advice, reply}; reply is a message to send back to the AI when something needed changing."""
    _need()
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Paste what your AI wrote first")
    if len(text) > MAX_PASTE:
        raise ValueError("That is too long to be a look. Paste only the look your AI wrote")
    found = _first_object(text)
    if found is None:
        raise ValueError(
            "I couldn't find a look in that text. Ask your AI to answer with only the look file, "
            "starting with { and ending with }")
    notes = []
    data = None
    for attempt in (found, _mend(found)):
        try:
            data = json.loads(attempt)
            if attempt is not found:
                _note(
                    notes, "mended",
                    "I fixed small typing slips in what your AI wrote (curly quotes, a comma at the "
                    "end or a missing closing brace).")
            break
        except ValueError:
            continue
    if not isinstance(data, dict):
        raise ValueError(
            "I found something between braces but couldn't read it as a look. Ask your AI to send "
            "the look again as plain JSON")
    around = text.replace(found, "", 1)
    around = re.sub(r"```[a-zA-Z]*", "", around).strip()
    if around:
        _note(notes, "words_around",
              "Your AI added words around the look. I used only the look itself.")
    given = dict(data)
    if "base" in given and given["base"] not in screen_looks.BUILTIN:
        _note(notes,
              "base",
              "The starting look \"%s\" isn't one the screen has, so I started from Enhanced."
              % str(given["base"])[:30],
              value=str(given["base"])[:30])
    for key in screen_looks.COLOUR_KEYS:
        if key not in given or given[key] is None:
            continue
        hexed = _as_hex(given[key])
        if hexed is None:
            _note(
                notes,
                "colour",
                '"%s" is "%s", which isn\'t a colour like #3AA0FF, so the starting look\'s colour '
                'stays.'
                % (key, str(given[key])[:20]),
                key=key,
                name=NAMES.get(key, key),
                value=str(given[key])[:20])
            given.pop(key)
        else:
            # abc, #abc and rgb(1, 2, 3) are read the way they were meant
            given[key] = hexed
    for key, allowed in _CHOICES.items():
        if key in given and given[key] not in allowed:
            _note(notes,
                  "choice",
                  '"%s" can\'t be "%s". The choices are %s, so I kept the starting look\'s.' %
                  (key, str(given[key])[:20], ", ".join(allowed)),
                  key=key,
                  value=str(given[key])[:20],
                  choices=", ".join(allowed))
    for key, low, high in (("panel_alpha", 0.0, 1.0), ("radius", 0, 24)):
        if key in given:
            try:
                num = float(given[key])
            except (TypeError, ValueError):
                _note(notes,
                      "number",
                      '"%s" must be a number, so I kept the starting look\'s.' % key,
                      key=key)
                continue
            if num < low or num > high:
                _note(notes,
                      "range",
                      '"%s" must be between %s and %s, so I brought it into range.' %
                      (key, low, high),
                      key=key,
                      low=low,
                      high=high)
    if len(" ".join(str(given.get("label") or "").split())) > 24:
        _note(notes, "label", "The name was longer than 24 letters, so I shortened it.")
    if len(" ".join(str(given.get("about") or "").split())) > 60:
        _note(notes, "about",
              "The one-line description was longer than 60 letters, so I shortened it.")
    extra = sorted(str(k)[:24] for k in given if k not in _KNOWN)
    if extra:
        _note(notes, "unknown", "The screen has no setting called %s, so I left %s out."
              % (", ".join('"%s"' % k for k in extra[:6]), "it" if len(extra) == 1 else "them"),
              names=", ".join(extra[:6]), count=len(extra))
    lk = screen_looks.clean(given, "My look")
    if isinstance(given.get("sounds"), dict):
        kept = lk.get("sounds") or {}
        lost = sorted(str(k)[:20] for k in given["sounds"] if k not in kept)
        if lost:
            _note(notes,
                  "tunes",
                  "I left out the tunes for %s: they were not notes the speaker can play."
                  % ", ".join(lost[:6]),
                  names=", ".join(lost[:6]),
                  count=len(lost))
    elif "sounds" in given:
        _note(notes, "tunes_shape",
              "The tunes weren't written the way the guide shows, so I left them out.")
    if source != "file":
        lk["made_with"] = "ai"
    reply = None
    if notes:
        reply = (
            "Thanks, I tried your look. I could use it, but the screen needed to change a few "
            "things:\n- " + "\n- ".join(n["text"] for n in notes) +
            "\nPlease send the whole look again as one JSON file with only the settings and choices "
            "from the guide, and no other words around it.")
    return {"look": lk, "notes": notes, "advice": advice(lk), "reply": reply}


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
                raise ValueError(
                    "The screen shows %d looks of your own at most. Delete one to keep this one"
                    % MAX)
        else:
            if len(existing) >= MAX:
                raise ValueError(
                    "The screen shows %d looks of your own at most. Delete one to keep this one"
                    % MAX)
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
