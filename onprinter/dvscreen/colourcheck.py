"""
The colour checker's readings, without a computer.

The checker (a Pico W with a colour sensor at each feeder) sends its readings to Deja Vu1. Deja Vu1 usually runs on
a computer, but the printer can run it too: the phone page started by the install. Point the checker at the printer's
own address (http://<printer>:8000) and this screen reads the same answers from 127.0.0.1, with no computer switched
on. Readings are notes only: a mismatch never stops a print.
"""

import http.client
import json
import math
import urllib.request

# The same limits as Deja Vu1's colour check gives a colour the sensor read (CIEDE2000 with lightness counting half:
# a strand reads brighter or darker with where it sits). Kept equal to backend/bench_colour.py by a test.
MATCH = 9
WARN = 14


def _rgb(hexstr):
    s = str(hexstr or "").lstrip("#")
    try:
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def _lab(rgb):
    """CIELAB of an sRGB colour (D65)."""
    r, g, b = [c / 3294.6 if c <= 10.31475 else ((c / 255.0 + 0.055) / 1.055) ** 2.4 for c in rgb]
    xyz = ((0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047,
           0.2126729 * r + 0.7151522 * g + 0.0721750 * b,
           (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883)
    fx, fy, fz = [
        t**(1.0 / 3) if t > (6.0 / 29)**3 else t / (3 * (6.0 / 29)**2) + 4.0 / 29 for t in xyz
    ]
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def distance(a, b):
    """How far apart two colours look: CIEDE2000 (2:1:1), 0 when they are identical."""
    ra, rb = _rgb(a), _rgb(b)
    if ra is None or rb is None:
        return None
    (l1, a1, b1), (l2, a2, b2) = _lab(ra), _lab(rb)
    mean_c = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    g = 1.5 - 0.5 * math.sqrt(mean_c ** 7 / (mean_c ** 7 + 25.0 ** 7))
    a1, a2 = a1 * g, a2 * g
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    h1 = math.degrees(math.atan2(b1, a1)) % 360 if (a1 or b1) else 0.0
    h2 = math.degrees(math.atan2(b2, a2)) % 360 if (a2 or b2) else 0.0
    turn = 0.0 if not c1 * c2 else (h2 - h1 + 180) % 360 - 180
    if not c1 * c2:
        mean_h = h1 + h2
    elif abs(h1 - h2) <= 180:
        mean_h = (h1 + h2) / 2
    else:
        mean_h = (h1 + h2 + (360 if h1 + h2 < 360 else -360)) / 2
    mean_l, mean_c = (l1 + l2) / 2, (c1 + c2) / 2

    def cos(angle):
        return math.cos(math.radians(angle))
    t = (1 - 0.17 * cos(mean_h - 30) + 0.24 * cos(2 * mean_h) + 0.32 * cos(3 * mean_h + 6)
         - 0.20 * cos(4 * mean_h - 63))
    d_l = (l2 - l1) / (2 * (1 + 0.015 * (mean_l - 50) ** 2 / math.sqrt(20 + (mean_l - 50) ** 2)))
    d_c = (c2 - c1) / (1 + 0.045 * mean_c)
    d_h = 2 * math.sqrt(c1 * c2) * math.sin(math.radians(turn) / 2) / (1 + 0.015 * mean_c * t)
    twist = -2 * math.sqrt(mean_c ** 7 / (mean_c ** 7 + 25.0 ** 7)) * math.sin(
        math.radians(60 * math.exp(-((mean_h - 275) / 25.0) ** 2)))
    return math.sqrt(max(0.0, d_l ** 2 + d_c ** 2 + d_h ** 2 + twist * d_c * d_h))


def _follow(prefs):
    """Use the sensitivity chosen in Deja Vu1 (its limits for a reading), when it sends sensible ones."""
    global MATCH, WARN
    match, close = prefs.get("reading_match"), prefs.get("reading_close")
    if (isinstance(match, (int, float)) and isinstance(close, (int, float))
            and 0 < match <= close <= 100):
        MATCH, WARN = match, close


def verdict(seen, want):
    """'match', 'close' or 'different' for two #RRGGBB colours, or None if either is missing."""
    d = distance(seen, want)
    if d is None:
        return None
    return "match" if d <= MATCH else ("close" if d <= WARN else "different")


def read(port=8000, timeout=1.5):
    """{head index: '#RRGGBB'} from the phone page's colour checker, or None when nothing answers."""
    req = urllib.request.Request("http://127.0.0.1:%d/api/colorcheck/sensors" % int(port))
    req.add_header("Host", "localhost:%d" % int(port))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            got = json.loads(resp.read().decode("utf-8") or "{}")
    # a half answer is "nothing", never an error on the screen
    except (OSError, ValueError, http.client.HTTPException):
        return None
    prefs = got.get("prefs") if isinstance(got, dict) and isinstance(got.get("prefs"), dict) else {}
    if prefs.get("on_screen") is False:
        return {}           # the owner chose not to show the checker's colours on this screen
    _follow(prefs)
    out = {}
    rows = got.get("sensors") if isinstance(got, dict) else None
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        head = str(row.get("toolhead") or "")
        if (row.get("status") == "reading" and head[:1] == "T" and head[1:].isdigit()
                and _rgb(row.get("detected_hex"))):
            out[int(head[1:])] = "#" + str(row["detected_hex"]).lstrip("#").upper()[:6]
    return out
