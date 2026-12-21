"""
The colour checker's readings, without a computer.

The checker (a Pico W with a colour sensor at each feeder) sends its readings to Deja Vu1. Deja Vu1 usually runs on
a computer, but the printer can run it too: the phone page started by the install. Point the checker at the printer's
own address (http://<printer>:8000) and this screen reads the same answers from 127.0.0.1, with no computer switched
on. Readings are notes only: a mismatch never stops a print.
"""

import http.client
import json
import urllib.request

MATCH = 40          # the same tolerances as Deja Vu1's colour check (RGB distance)
WARN = 90


def _rgb(hexstr):
    s = str(hexstr or "").lstrip("#")
    try:
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def distance(a, b):
    ra, rb = _rgb(a), _rgb(b)
    if ra is None or rb is None:
        return None
    return sum((x - y) ** 2 for x, y in zip(ra, rb)) ** 0.5


def _follow(prefs):
    """Use the sensitivity chosen in Deja Vu1 (its match and close distances), when it sends sensible ones."""
    global MATCH, WARN
    match, close = prefs.get("match"), prefs.get("close")
    if isinstance(match, (int, float)) and isinstance(close, (int, float)) and 0 < match <= close <= 442:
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
    except (OSError, ValueError, http.client.HTTPException):    # a half answer is "nothing", never an error on the screen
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
        if row.get("status") == "reading" and head[:1] == "T" and head[1:].isdigit() and _rgb(row.get("detected_hex")):
            out[int(head[1:])] = "#" + str(row["detected_hex"]).lstrip("#").upper()[:6]
    return out
