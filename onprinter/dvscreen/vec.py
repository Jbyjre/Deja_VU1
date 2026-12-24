"""
Smooth shapes for icons and dots. Each shape is worked out as how much of every pixel it covers (0 to 1), from the
distance between the pixel's centre and the shape's edge, so lines and curves have soft edges instead of steps.
A finished mask is turned once into runs of fully covered pixels plus a short list of edge pixels, and the canvas
copies the runs and blends only the edges. Masks are cached by the caller, so the maths runs once per icon size.
"""

import math


def _clamp(v):
    return 0.0 if v <= 0.0 else (1.0 if v >= 1.0 else v)


class Mask:
    __slots__ = ("w", "h", "a", "sub", "alpha", "_runs")

    def __init__(self, w, h):
        self.w, self.h = int(w), int(h)
        self.a = [0.0] * (self.w * self.h)
        self.sub = False      # True: shapes cut away from what is drawn (the dark side of the moon)
        self.alpha = 1.0      # how strongly the next shapes count (a fading sound wave)
        self._runs = None

    # -- the core: visit every pixel near a shape and ask the shape how much of it is covered -------------------------
    def _each(self, x0, y0, x1, y1, cover):
        a, w = self.a, self.w
        for y in range(max(0, int(y0)), min(self.h, int(math.ceil(y1)) + 1)):
            py = y + 0.5
            row = y * w
            for x in range(max(0, int(x0)), min(w, int(math.ceil(x1)) + 1)):
                v = cover(x + 0.5, py)
                if v <= 0.0:
                    continue
                v *= self.alpha
                i = row + x
                if self.sub:
                    a[i] = min(a[i], 1.0 - v)
                elif v > a[i]:
                    a[i] = v
        self._runs = None

    def line(self, x0, y0, x1, y1, width):
        """A stroke with round ends."""
        half = width / 2.0
        dx, dy = x1 - x0, y1 - y0
        ll = dx * dx + dy * dy or 1e-9

        def cover(px, py):
            t = ((px - x0) * dx + (py - y0) * dy) / ll
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            ex, ey = px - (x0 + dx * t), py - (y0 + dy * t)
            return _clamp(half + 0.5 - math.sqrt(ex * ex + ey * ey))
        self._each(
            min(x0, x1) - half - 1,
            min(y0, y1) - half - 1,
            max(x0, x1) + half + 1,
            max(y0, y1) + half + 1, cover)

    def polyline(self, pts, width, closed=False):
        pts = list(pts)
        if closed:
            pts.append(pts[0])
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            self.line(ax, ay, bx, by, width)

    def circle(self, cx, cy, r):
        def cover(px, py):
            return _clamp(r + 0.5 - math.hypot(px - cx, py - cy))
        self._each(cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1, cover)

    def ring(self, cx, cy, r, width):
        half = width / 2.0

        def cover(px, py):
            return _clamp(half + 0.5 - abs(math.hypot(px - cx, py - cy) - r))
        self._each(cx - r - half - 1, cy - r - half - 1, cx + r + half + 1, cy + r + half + 1,
                   cover)

    def arc(self, cx, cy, r, a0, a1, width):
        """Part of a ring from angle a0 to a1 (radians, clockwise on screen from the right), with round ends."""
        half = width / 2.0
        span = (a1 - a0) % (2 * math.pi) or 2 * math.pi
        ends = [(cx + math.cos(a) * r, cy + math.sin(a) * r) for a in (a0, a0 + span)]

        def cover(px, py):
            ang = (math.atan2(py - cy, px - cx) - a0) % (2 * math.pi)
            if ang <= span:
                d = abs(math.hypot(px - cx, py - cy) - r)
            else:
                d = min(math.hypot(px - ex, py - ey) for ex, ey in ends)
            return _clamp(half + 0.5 - d)
        self._each(cx - r - half - 1, cy - r - half - 1, cx + r + half + 1, cy + r + half + 1,
                   cover)

    def rrect(self, x, y, w, h, r):
        """A filled rounded box."""
        cx, cy, hx, hy = x + w / 2.0, y + h / 2.0, w / 2.0 - r, h / 2.0 - r

        def cover(px, py):
            qx, qy = abs(px - cx) - hx, abs(py - cy) - hy
            out = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r
            return _clamp(0.5 - out)
        self._each(x - 1, y - 1, x + w + 1, y + h + 1, cover)

    def poly(self, pts):
        """A filled polygon (even-odd), soft along every edge."""
        pts = [(float(a), float(b)) for a, b in pts]
        edges = list(zip(pts, pts[1:] + pts[:1]))

        def cover(px, py):
            inside = False
            best = 1e9
            for (ax, ay), (bx, by) in edges:
                if (ay > py) != (by > py) and px < (bx - ax) * (py - ay) / (by - ay) + ax:
                    inside = not inside
                dx, dy = bx - ax, by - ay
                ll = dx * dx + dy * dy or 1e-9
                t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / ll))
                d = math.hypot(px - ax - dx * t, py - ay - dy * t)
                if d < best:
                    best = d
            return _clamp(0.5 + best) if inside else _clamp(0.5 - best)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self._each(min(xs) - 1, min(ys) - 1, max(xs) + 1, max(ys) + 1, cover)

    # -- output ---------------------------------------------------------------------------------------------------
    def runs(self):
        """(full, edges): full = [(y, x0, x1)] fully covered spans; edges = [(x, y, coverage)]."""
        if self._runs is None:
            full, edges = [], []
            a, w = self.a, self.w
            for y in range(self.h):
                start = None
                for x in range(w + 1):
                    v = a[y * w + x] if x < w else 0.0
                    if v >= 0.98:
                        if start is None:
                            start = x
                        continue
                    if start is not None:
                        full.append((y, start, x))
                        start = None
                    if v > 0.03:
                        edges.append((x, y, v))
            self._runs = (full, edges)
        return self._runs


_DISCS = {}


def disc(r):
    """A cached filled circle mask of radius r (half-pixel steps), centred in its box."""
    key = round(r * 2) / 2.0
    m = _DISCS.get(key)
    if m is None:
        size = int(math.ceil(key * 2)) + 2
        m = Mask(size, size)
        m.circle(size / 2.0, size / 2.0, key)
        m.runs()
        _DISCS[key] = m
    return m


def ring_mask(r, width):
    key = ("ring", round(r * 2) / 2.0, round(width * 2) / 2.0)
    m = _DISCS.get(key)
    if m is None:
        size = int(math.ceil(key[1] * 2 + key[2])) + 2
        m = Mask(size, size)
        m.ring(size / 2.0, size / 2.0, key[1], key[2])
        m.runs()
        _DISCS[key] = m
    return m
