"""
A filament spool drawn as a small solid object: two plastic flanges seen at three quarters, the wound filament
between them shaded like a cylinder with its strands showing, and three windows in the front flange that turn as
the spool turns. Rendered once per colour, size and step, then copied: solid pixels row by row and only the soft
edge pixels blended, so a spool costs about as much as a small picture.

The spool shows the colour and whether a head has filament at all. It never shows an amount left: the printer
doesn't report one.
"""

import math

from .canvas import mix

STEPS = 12          # how many turning positions a spool has (one full turn of its windows)
_CACHE = {}
_LIGHT = (-0.45, -0.75)     # light from above, a little to the left


def _shade(c, k):
    """c lit by k: below 1 darker, above 1 towards white."""
    if k <= 1.0:
        return tuple(int(v * k) for v in c)
    t = min(1.0, k - 1.0)
    return tuple(int(v + (255 - v) * t) for v in c)


def _render(colour, size, step, empty, flange):
    """RGBA pixels (a list of (r, g, b, a) rows) of one spool, supersampled 3 by 3 for smooth edges."""
    w = h = int(size)
    cx, cy = w * 0.5, h * 0.5
    R = h * 0.46                 # flange radius
    a = R * 0.40                 # how wide a flange ellipse looks from three quarters
    d = w * 0.13                 # half the distance between the flanges
    hub = R * 0.30
    rf = hub if empty else R * 0.84     # how far the filament is wound out
    turn = step / float(STEPS) * (2 * math.pi / 3)
    rows = []
    ss = 3
    for y in range(h):
        row = []
        for x in range(w):
            acc = [0.0, 0.0, 0.0]
            cover = 0
            for sy in range(ss):
                for sx in range(ss):
                    px = x + (sx + 0.5) / ss
                    py = y + (sy + 0.5) / ss
                    c = _sample(px, py, cx, cy, R, a, d, hub, rf, turn, colour, flange, empty)
                    if c is not None:
                        acc[0] += c[0]
                        acc[1] += c[1]
                        acc[2] += c[2]
                        cover += 1
            if cover:
                row.append((int(acc[0] / cover), int(acc[1] / cover), int(acc[2] / cover),
                            cover / float(ss * ss)))
            else:
                row.append(None)
        rows.append(row)
    return rows


def _in_ellipse(px, py, ex, ey, rx, ry):
    dx, dy = (px - ex) / rx, (py - ey) / ry
    return dx * dx + dy * dy, dx, dy


def _sample(px, py, cx, cy, R, a, d, hub, rf, turn, colour, flange, empty):
    fx, bx = cx - d, cx + d           # front flange centre (left, nearer) and back flange centre
    # front flange, nearest: a smoked plastic disc with three windows, a lit rim and the hub hole
    q, dx, dy = _in_ellipse(px, py, fx, cy, a, R)
    if q <= 1.0:
        hq, _, _ = _in_ellipse(px, py, fx, cy, a * 0.30, hub)
        if hq <= 1.0:
            # the hole, with a thin inner edge
            return None if hq < 0.70 else _shade(flange, 0.55)
        ang = math.atan2(dy, dx) - turn
        rr = math.sqrt(q)
        window = 0.45 < rr < 0.86 and math.cos(3 * ang) > 0.35
        if window:
            # through the window: the end of the wound filament (or the empty core behind)
            if rr * R < rf:
                ring = 0.92 + 0.08 * math.cos(rr * R * 2.4)
                return _shade(colour, 0.72 * ring)
            return _shade(flange, 0.40)
        rim = 1.0 - rr
        lit = 1.0 + 0.35 * max(0.0, -(dx * _LIGHT[0] + dy * _LIGHT[1]))
        if rim < 0.08:
            lit += 0.35 * (1.0 - rim / 0.08) * max(0.0, -dy)
        return _shade(flange, lit)
    # the filament (or the bare core) between the flanges, a cylinder lying on its side
    if fx <= px <= bx + a * (rf / R) and abs(py - cy) <= rf:
        inside = px <= bx or _in_ellipse(px, py, bx, cy, a * (rf / R), rf)[0] <= 1.0
        if inside:
            ny = (py - cy) / rf
            k = 0.60 + 0.42 * max(0.0, 1.0 - (ny + 0.45) ** 2 * 1.4)
            k += 0.45 * max(0.0, 1.0 - abs(ny + 0.55) * 7.0)        # the shine along the top
            strands = 0.95 + 0.05 * math.cos(px * 2.2 + abs(ny) * 3.0)
            if empty:
                return _shade(_shade(flange, 1.25), k * 0.9)
            return _shade(colour, k * strands)
    # back flange, furthest: the same plastic, darker, mostly hidden
    q, dx, dy = _in_ellipse(px, py, bx, cy, a, R)
    if q <= 1.0:
        hq, _, _ = _in_ellipse(px, py, bx, cy, a * 0.30, hub)
        if hq <= 1.0:
            return None
        return _shade(flange, 0.78 + 0.25 * max(0.0, -dy))
    return None


class Sprite:
    """Pixels ready to copy: per row, runs of solid pixels and a list of soft edge pixels."""

    def __init__(self, rows):
        self.h = len(rows)
        self.w = len(rows[0]) if rows else 0
        self.runs = []       # (y, x0, [rgb, ...])
        self.edges = []      # (x, y, rgb, alpha)
        for y, row in enumerate(rows):
            run = None
            for x, p in enumerate(row + [None]):
                if p is not None and p[3] >= 0.999:
                    if run is None:
                        run = (x, [])
                    run[1].append(p[:3])
                    continue
                if run is not None:
                    self.runs.append((y, run[0], run[1]))
                    run = None
                if p is not None:
                    self.edges.append((x, y, p[:3], p[3]))

    def _bytes(self, order):
        out = getattr(self, "_b_" + order, None)
        if out is None:
            out = [(y, x0, b"".join(
                bytes((c[0], c[1], c[2], 255) if order == "rgbx" else (c[2], c[1], c[0], 255))
                for c in pix))
                   for y, x0, pix in self.runs]
            setattr(self, "_b_" + order, out)
        return out

    def draw(self, cv, x, y):
        x, y = int(x), int(y)
        cx0, cy0, cx1, cy1 = cv.clip
        buf, cw = cv.buf, cv.w
        for yy, x0, data in self._bytes(cv.order):
            py = y + yy
            if not cy0 <= py < cy1:
                continue
            a, b = x + x0, x + x0 + len(data) // 4
            lo, hi = max(a, cx0), min(b, cx1)
            if hi <= lo:
                continue
            o = (py * cw + lo) * 4
            buf[o:o + (hi - lo) * 4] = data[(lo - a) * 4:(hi - a) * 4]
        for ex, ey, c, al in self.edges:
            px, py = x + ex, y + ey
            if cx0 <= px < cx1 and cy0 <= py < cy1:
                cv.hline(px, px + 1, py, mix(cv.get(px, py), c, al))


def sprite(colour, size, step=0, empty=False, flange=(52, 56, 62)):
    size = max(12, int(size))
    key = (tuple(colour), size, step % STEPS, bool(empty), tuple(flange))
    sp = _CACHE.get(key)
    if sp is None:
        if len(_CACHE) > 160:
            _CACHE.clear()
        sp = _CACHE[key] = Sprite(_render(tuple(colour), size, step % STEPS, empty, tuple(flange)))
    return sp


def draw(cv, cx, cy, size, colour, phase=0.0, empty=False, flange=(52, 56, 62)):
    """A spool centred on (cx, cy). phase 0 to 1 turns its windows once round; hold it to keep the spool still."""
    sp = sprite(colour, size, int(round((phase % 1.0) * STEPS)) % STEPS, empty, flange)
    sp.draw(cv, cx - sp.w / 2.0, cy - sp.h / 2.0)
    return sp
