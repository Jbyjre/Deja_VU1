"""
The wall behind every page: a gradient, a soft glow, a drafting grid, a dot grid, diagonal stripes or waves. Drawn once per look and screen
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


def dot_colours(look):
    """(quiet dot, lit dot) for a look: the wall nudged toward its quiet words, and toward its highlight."""
    wall = rgb(look["wall_top"])
    return mix(wall, rgb(look["muted"]), 0.30), rgb(look["accent"])


def _dots(cv, look):
    """The dot field at rest (dotfield.py): the same dots, in the same places, the live field draws."""
    from . import dotfield
    _base(cv, look)
    quiet, _lit = dot_colours(look)
    for x, y in dotfield.rest_points(cv.w, cv.h):
        dotfield.draw_dot(cv, x, y, dotfield.BASE_R, quiet)


def _stripes(cv, look, step=12):
    """Thin diagonal lines, like a carbon weave seen from a step back."""
    _base(cv, look)
    line = mix(rgb(look["wall_top"]), rgb(look.get("glow") or look["muted"]), 0.55)
    for y in range(cv.h):
        for x in range((step - y) % step, cv.w, step):
            cv.fill(x, y, 2, 1, line)


def _waves(cv, look):
    """Soft bands that rise and fall across the lower half, drawn in the glow colour."""
    _base(cv, look)
    top, glow = rgb(look["wall_top"]), rgb(look.get("glow") or look["accent"])
    for band in range(3):
        base_y = cv.h * (0.55 + band * 0.15)
        strength = 0.35 + band * 0.2
        for x in range(0, cv.w, 2):
            y0 = int(base_y + math.sin(x / cv.w * math.pi * (2 + band) + band) * cv.h * 0.05)
            for y in range(max(0, y0), cv.h, 1):
                fade = min(1.0, (y - y0) / 40.0)
                cv.fill(
                    x, y, 2, 1,
                    mix(cv.get(x, y) if hasattr(cv, "get") else top, glow, strength * 0.25 * fade))


# no glow
DRAW = {
    "gradient": _base, "glow": _base, "grid": _grid, "dots": _dots, "stripes": _stripes,
    "waves": _base
}


def paint(cv, look):
    """Fill the whole canvas with the look's wall, from the cache after the first time."""
    key, buf = current(cv, look)
    cv.buf[:] = buf


def paint_plain(cv, look):
    """The wall without its dots (the dot field draws them itself while it moves)."""
    key = (cv.w, cv.h, cv.order, "plain", look["wall_top"])
    buf = _CACHE.get(key)
    if buf is None:
        tmp = Canvas(cv.w, cv.h, cv.order)
        _base(tmp, look)
        buf = _CACHE[key] = bytes(tmp.buf)
    cv.buf[:] = buf


def current(cv, look):
    """(key, bytes) of the look's wall at this canvas size: what glass panels see behind them."""
    key = (cv.w, cv.h, cv.order, look.get("wall"), look["wall_top"], look["wall_bottom"],
           look.get("glow"), look.get("glow2"), look["accent"], look["muted"])
    buf = _CACHE.get(key)
    if buf is None:
        tmp = Canvas(cv.w, cv.h, cv.order)
        DRAW.get(look.get("wall"), _base)(tmp, look)
        buf = bytes(tmp.buf)
        if len(_CACHE) > 6:
            _CACHE.clear()
        _CACHE[key] = buf
    return key, buf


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


_ARCS = {}
# a car-style dial: opens at the bottom, runs clockwise from lower left
GAUGE_START, GAUGE_SWEEP = 0.625, 0.75


def _arc_table(r, thick, start, sweep):
    rows = []
    for dx, dy, f, cover in _ring_table(r, thick):
        t = ((f - start) % 1.0) / sweep
        if t <= 1.0:
            rows.append((dx, dy, t, cover))
    return rows


def arc(cv, cx, cy, r, thick, frac, track, fill, start=GAUGE_START, sweep=GAUGE_SWEEP, shine=None):
    """A dial: an arc of `sweep` turns from `start` (turns clockwise from the top), its first `frac` in `fill`.
    `shine` is (where 0 to 1, colour): a soft bright patch that travels along the filled part."""
    key = (r, thick, start, sweep)
    table = _ARCS.get(key)
    if table is None:
        table = _ARCS[key] = _arc_table(r, thick, start, sweep)
    frac = max(0.0, min(1.0, frac))
    cx, cy = int(cx), int(cy)
    for dx, dy, t, cover in table:
        col = fill if t <= frac else track
        if shine and t <= frac:
            near = 1.0 - abs(t - shine[0] * frac) / 0.06
            if near > 0:
                col = mix(col, shine[1], 0.55 * near)
        x, y = cx + dx, cy + dy
        if cover < 1.0:
            col = mix(cv.get(x, y), col, cover)
        cv.hline(x, x + 1, y, col)


def arc_point(cx, cy, r, t, start=GAUGE_START, sweep=GAUGE_SWEEP):
    """Where `t` (0 to 1 along the dial) sits on a circle of radius r."""
    a = (start + sweep * t) * 2 * math.pi
    return cx + r * math.sin(a), cy - r * math.cos(a)
