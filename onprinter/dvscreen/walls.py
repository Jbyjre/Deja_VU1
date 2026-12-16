"""
The wall behind every page: a gradient, a soft glow, a drafting grid or a dot grid. Drawn once per look and screen
size, then copied each frame, so a glow costs the printer nothing after the first frame.
Also the progress ring of the focus layout, from a table of ring pixels worked out once per size.
"""

import math

from .canvas import Canvas, mix, rgb

_CACHE = {}
_RINGS = {}


def _base(cv, look):
    cv.gradient(0, 0, cv.w, cv.h, rgb(look["wall_top"]), rgb(look["wall_bottom"]))


def _glow(cv, look):
    top, bottom = rgb(look["wall_top"]), rgb(look["wall_bottom"])
    g1 = rgb(look.get("glow") or look["accent"])
    g2 = rgb(look.get("glow2") or look.get("glow") or look["accent"])
    w, h = cv.w, cv.h
    blobs = [(w * 0.18, h * 0.05, w * 0.55, g1, 0.55), (w * 0.92, h * 0.95, w * 0.6, g2, 0.45)]
    step = 4
    for y in range(h):
        base = mix(top, bottom, y / max(1, h - 1))
        for x in range(0, w, step):
            c = base
            for bx, by, r, col, strength in blobs:
                d = math.hypot(x - bx, (y - by) * 1.3) / r
                if d < 1.0:
                    c = mix(c, col, strength * (1.0 - d) ** 2)
            cv.hline(x, x + step, y, c)


def _grid(cv, look, step=24):
    _base(cv, look)
    line = mix(rgb(look["wall_top"]), rgb(look.get("glow") or look["muted"]), 0.35)
    major = mix(rgb(look["wall_top"]), rgb(look.get("glow") or look["muted"]), 0.6)
    for i, y in enumerate(range(0, cv.h, step)):
        cv.hline(0, cv.w, y, major if i % 4 == 0 else line)
    for i, x in enumerate(range(0, cv.w, step)):
        cv.fill(x, 0, 1, cv.h, major if i % 4 == 0 else line)


def _dots(cv, look, step=20):
    _base(cv, look)
    dot = mix(rgb(look["wall_top"]), rgb(look.get("glow") or look["muted"]), 0.7)
    for y in range(step // 2, cv.h, step):
        for x in range(step // 2, cv.w, step):
            cv.fill(x, y, 2, 2, dot)


DRAW = {"gradient": _base, "glow": _glow, "grid": _grid, "dots": _dots}


def paint(cv, look):
    """Fill the whole canvas with the look's wall, from the cache after the first time."""
    key = (cv.w, cv.h, cv.order, look.get("wall"), look["wall_top"], look["wall_bottom"], look.get("glow"),
           look.get("glow2"), look["accent"], look["muted"])
    buf = _CACHE.get(key)
    if buf is None:
        tmp = Canvas(cv.w, cv.h, cv.order)
        DRAW.get(look.get("wall"), _base)(tmp, look)
        buf = bytes(tmp.buf)
        if len(_CACHE) > 6:
            _CACHE.clear()
        _CACHE[key] = buf
    cv.buf[:] = buf


def _ring_table(r, thick):
    rows = []
    inner = r - thick
    for dy in range(-r - 1, r + 2):
        for dx in range(-r - 1, r + 2):
            d = math.hypot(dx + 0.5, dy + 0.5)
            cover = min(1.0, r + 0.5 - d, d - inner + 0.5)
            if cover <= 0:
                continue
            frac = (math.atan2(dx + 0.5, -(dy + 0.5)) / (2 * math.pi)) % 1.0
            rows.append((dx, dy, frac, min(1.0, cover)))
    return rows


def ring(cv, cx, cy, r, thick, frac, track, fill):
    """A ring with the first `frac` of it (clockwise from the top) in `fill`, the rest in `track`."""
    key = (r, thick)
    table = _RINGS.get(key)
    if table is None:
        table = _RINGS[key] = _ring_table(r, thick)
    frac = max(0.0, min(1.0, frac))
    cx, cy = int(cx), int(cy)
    for dx, dy, f, cover in table:
        x, y = cx + dx, cy + dy
        col = fill if f <= frac else track
        if cover < 1.0:
            col = mix(cv.get(x, y), col, cover)
        cv.hline(x, x + 1, y, col)
