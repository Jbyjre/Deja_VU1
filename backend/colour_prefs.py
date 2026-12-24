"""
The colour checker's own options, and how its readings are steadied.

Options (Settings in the colour checker's setup window, kept in <data>/colour_checker_prefs.json):
  sensitivity  how far a colour may be from the file's before the note says so: relaxed, normal or strict
  smoothing    how many agreeing readings make the colour shown: off (each reading as it comes), steady, very steady
  on_screen    whether the printer's own screen shows the checker's colours
  names        a short name for each head's sensor ("Left top"), shown beside the head number

Every option only changes words on a screen. None of them can stop a print: a mismatch is a note and the print
goes ahead when the person presses Print.

Steadying (`smooth`): the shown colour is the middle value, channel by channel, of the newest readings that agree
with each other. One reading that jumps away is held back as "changing" until the next reading agrees with it, so a
real change of filament shows after two readings and a single odd reading never shows at all.
"""

import os
import threading

import storage

_DATA_DIR = storage.DATA_DIR
_PATH = os.path.join(_DATA_DIR, "colour_checker_prefs.json")
_lock = threading.Lock()

SENSITIVITY = ("relaxed", "normal", "strict")
NORMAL = (40, 90)    # color_check.MATCH_TOLERANCE and WARN_TOLERANCE (a test keeps them equal)
TOLERANCES = {"relaxed": (60, 120), "strict": (25, 60)}   # normal: the colour check's own figures
# The same three choices for a colour the sensor read: CIEDE2000 (2:1:1), from bench_colour.strand_difference. Normal
# comes from the bench test of 22 December 2026 (docs/colour-checker-benchmark.md): every right spool read within 14.
READING_TOLERANCES = {"relaxed": (12, 20), "normal": (9, 14), "strict": (6, 10)}
SMOOTHING = {"off": 1, "steady": 5, "very_steady": 9}
HISTORY = max(SMOOTHING.values())
# RGB distance past which a reading counts as a different colour, not a wobble of the same one
CHANGE = 45
HEADS = ("T0", "T1", "T2", "T3")
MAX_NAME = 24
DEFAULTS = {"sensitivity": "normal", "smoothing": "steady", "on_screen": True, "names": {}}


def _clean(data):
    data = data if isinstance(data, dict) else {}
    out = dict(DEFAULTS)
    if data.get("sensitivity") in SENSITIVITY:
        out["sensitivity"] = data["sensitivity"]
    if data.get("smoothing") in SMOOTHING:
        out["smoothing"] = data["smoothing"]
    if isinstance(data.get("on_screen"), bool):
        out["on_screen"] = data["on_screen"]
    names = data.get("names") if isinstance(data.get("names"), dict) else {}
    out["names"] = {head: " ".join(str(names[head]).split())[:MAX_NAME] for head in HEADS
                    if isinstance(names.get(head), str) and names[head].strip()}
    return out


def get():
    with _lock:
        return _clean(storage.load_json(_PATH, {}))


def update(body):
    """Change the options named in body; anything not named stays. A value that is not offered is refused in words."""
    if not isinstance(body, dict):
        raise ValueError("Send the options as an object")
    with _lock:
        now = _clean(storage.load_json(_PATH, {}))
        if "sensitivity" in body:
            if body["sensitivity"] not in SENSITIVITY:
                raise ValueError("Sensitivity is relaxed, normal or strict")
            now["sensitivity"] = body["sensitivity"]
        if "smoothing" in body:
            if body["smoothing"] not in SMOOTHING:
                raise ValueError("Steadiness is off, steady or very_steady")
            now["smoothing"] = body["smoothing"]
        if "on_screen" in body:
            if not isinstance(body["on_screen"], bool):
                raise ValueError("on_screen is true or false")
            now["on_screen"] = body["on_screen"]
        if "names" in body:
            names = body["names"]
            if (not isinstance(names, dict)
                    or any(h not in HEADS or not isinstance(v, str) for h, v in names.items())):
                raise ValueError("Names are given per head, T0 to T3, as text")
            merged = dict(now["names"])
            merged.update(names)
            now["names"] = merged
        now = _clean(now)
        storage.save_json(_PATH, now)
        return now


def tolerances(match, warn, sensitivity=None):
    """The (match, close) distances for the chosen sensitivity; normal keeps the colour check's own figures."""
    level = sensitivity or get()["sensitivity"]
    return TOLERANCES.get(level, (match, warn))


def reading_tolerances(sensitivity=None):
    """The (match, close) differences for a colour the sensor read, for the chosen sensitivity."""
    return READING_TOLERANCES[sensitivity or get()["sensitivity"]]


def _rgb(value):
    s = str(value or "").lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def _distance(a, b):
    return sum((x - y) ** 2 for x, y in zip(_rgb(a), _rgb(b))) ** 0.5


def _median(values):
    ordered = sorted(values)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 else int(round((ordered[mid - 1] + ordered[mid]) / 2.0))


def _middle(hexes):
    rgbs = [_rgb(h) for h in hexes]
    return "#%02x%02x%02x" % tuple(_median([c[k] for c in rgbs]) for k in range(3))


def _agreeing(hexes):
    """The newest readings, newest last, that sit within CHANGE of the newest one, stopping at the first that doesn't."""
    run = []
    for h in reversed(hexes):
        if run and _distance(h, hexes[-1]) > CHANGE:
            break
        run.append(h)
    return list(reversed(run))


def smooth(history, window=None):
    """
    (shown hex, readings it rests on, changing) for a head's recent good readings, oldest first.

    window: how many readings may count (1 shows each reading as it comes). changing is True while the newest
    reading jumped away from the ones before it and no second reading has agreed with it yet; the colour shown
    is then the earlier one.
    """
    window = SMOOTHING[get()["smoothing"]] if window is None else max(1, int(window))
    recent = [h for h in history if isinstance(h, str)][-window:]
    if not recent:
        return None, 0, False
    if window == 1:
        return recent[-1], 1, False
    run = _agreeing(recent)
    if len(run) >= 2 or len(recent) == 1:
        return _middle(run), len(run), False
    earlier = _agreeing(recent[:-1])
    return _middle(earlier), len(earlier), True
