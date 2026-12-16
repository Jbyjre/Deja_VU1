"""
Icons drawn from lines and shapes, so they stay sharp at any size and take a look's colours. Several move:
the heater's waves rise, the fan turns, the nozzle lays down layers, the light glows. `phase` runs from 0 to 1
and loops; pass the same phase every frame and an icon holds still.

Also the start-up picture: a wireframe U1 that turns on the spot while a small print grows on its bed.
"""

import math

from . import vec
from .canvas import mix

NAMES = ("home", "files", "controls", "help", "settings", "heat", "print", "pause", "play", "stop", "check",
         "warn", "light", "fan", "speaker", "moon", "phone", "spool", "spark", "mix", "layers", "eye", "queue", "note",
         "palette", "axes", "bell", "sliders", "wifi")
# Icons whose drawing changes with the phase; the rest are drawn once per size and colour and copied.
MOVING = {"settings": 24, "heat": 24, "print": 32, "fan": 24, "speaker": 16, "spool": 24, "spark": 16, "layers": 24,
          "light": 16, "warn": 16, "controls": 24, "eye": 24, "queue": 16, "bell": 16, "wifi": 16, "check": 1}
_MASKS = {}
TAU = 2 * math.pi


def tri(cv, pts, c):
    """A filled triangle, by scanlines."""
    (x0, y0), (x1, y1), (x2, y2) = sorted(pts, key=lambda p: p[1])
    if y2 == y0:
        return

    def at(ya, xa, yb, xb, y):
        return xa if yb == ya else xa + (xb - xa) * (y - ya) / (yb - ya)
    for y in range(int(y0), int(y2) + 1):
        a = at(y0, x0, y2, x2, y)
        b = at(y0, x0, y1, x1, y) if y < y1 else at(y1, x1, y2, x2, y)
        cv.hline(min(a, b), max(a, b) + 1, y, c)


class _Pen:
    """Draws on a mask in a 24-unit grid, so every icon shares one stroke weight and set of proportions."""

    def __init__(self, m, size):
        self.m = m
        self.k = size / 24.0
        self.o = 1.5
        self.sw = max(1.5, 2.0 * self.k)

    def p(self, x, y):
        return self.o + x * self.k, self.o + y * self.k

    def line(self, x0, y0, x1, y1, w=None):
        a, b = self.p(x0, y0)
        c, d = self.p(x1, y1)
        self.m.line(a, b, c, d, self.sw if w is None else w * self.k)

    def lines(self, pts, closed=False, w=None):
        pts = list(pts)
        if closed:
            pts.append(pts[0])
        for (a, b), (c, d) in zip(pts, pts[1:]):
            self.line(a, b, c, d, w)

    def ring(self, cx, cy, r, w=None):
        a, b = self.p(cx, cy)
        self.m.ring(a, b, r * self.k, self.sw if w is None else w * self.k)

    def arc(self, cx, cy, r, a0, a1, w=None):
        a, b = self.p(cx, cy)
        self.m.arc(a, b, r * self.k, a0, a1, self.sw if w is None else w * self.k)

    def disc(self, cx, cy, r):
        a, b = self.p(cx, cy)
        self.m.circle(a, b, r * self.k)

    def box(self, x, y, w, h, r):
        a, b = self.p(x, y)
        self.m.rrect(a, b, w * self.k, h * self.k, r * self.k)

    def poly(self, pts):
        self.m.poly([self.p(x, y) for x, y in pts])


def mask(name, size, phase=0.0):
    """The cached coverage mask of an icon at a size and phase."""
    steps = MOVING.get(name)
    q = int(round((phase % 1.0) * steps)) % steps if steps and steps > 1 else 0
    size = max(8, int(round(size)))
    key = (name, size, q)
    m = _MASKS.get(key)
    if m is None:
        fn = globals().get("_" + name)
        m = vec.Mask(size + 3, size + 3)
        if fn:
            fn(_Pen(m, size), (q / steps) if steps and steps > 1 else 0.0)
        m.runs()
        if len(_MASKS) > 900:
            _MASKS.clear()
        _MASKS[key] = m
    return m


def draw(cv, name, cx, cy, size, c, phase=0.0, bg=None):
    """Draw icon `name` centred on (cx, cy), about `size` pixels across, with soft edges. bg is no longer needed (the
    edges blend with whatever is already drawn) and stays only so older callers keep working."""
    m = mask(name, size, phase)
    cv.blend_mask(m, int(round(cx - m.w / 2.0)), int(round(cy - m.h / 2.0)), c)


def _ease(t):
    return 0.5 - 0.5 * math.cos(t * TAU)


# -- the icons, each on a 24 by 24 grid with the stroke two units wide ---------------------------------------------
def _home(d, p):
    d.lines([(3.5, 11.5), (12, 4), (20.5, 11.5)])
    d.lines([(6, 10), (6, 20), (18, 20), (18, 10)])
    d.box(10, 14, 4, 6, 1.2)


def _print(d, p):
    # nozzle travelling over a part that grows layer by layer
    nx = 12 + math.sin(p * TAU) * 5
    d.poly([(nx - 4.5, 3), (nx + 4.5, 3), (nx + 4.5, 7), (nx + 1.6, 10.5), (nx - 1.6, 10.5), (nx - 4.5, 7)])
    d.line(3, 20.5, 21, 20.5)
    layers = 1 + int(p * 3) % 3 if p else 2
    for i in range(layers):
        d.line(7.5, 17.4 - i * 2.6, 16.5, 17.4 - i * 2.6, 1.8)


def _files(d, p):
    _print(d, 0.0)


def _controls(d, p):
    for i, base in enumerate((0.3, 0.7, 0.45)):
        y = 6 + i * 6
        k = base + 0.12 * math.sin((p + i / 3.0) * TAU) if p else base
        d.line(4, y, 20, y, 1.8)
        x = 4 + 16 * k
        d.disc(x, y, 2.6)


_sliders = _controls


def _help(d, p):
    d.ring(12, 12, 8.6)
    d.arc(12, 9.6, 3.0, math.pi * 1.0, math.pi * 0.35)
    d.line(13.3, 12.3, 12, 13.6)
    d.line(12, 13.6, 12, 14.4)
    d.disc(12, 17.4, 1.35)


def _settings(d, p):
    spin = p * TAU / 8
    for i in range(8):
        a = spin + i * TAU / 8
        d.line(12 + math.cos(a) * 7.0, 12 + math.sin(a) * 7.0, 12 + math.cos(a) * 8.8, 12 + math.sin(a) * 8.8, 3.8)
    d.ring(12, 12, 6.2, 2.4)
    d.ring(12, 12, 2.6, 2.0)


def _heat(d, p):
    for i, x in enumerate((7, 12, 17)):
        pts = []
        for j in range(9):
            yy = 18 - j * 1.6
            off = math.sin((j / 8.0) * TAU * 0.9 - p * TAU + i * 0.6) * 1.6
            pts.append((x + off, yy))
        d.lines(pts)
    d.line(4, 21, 20, 21)


def _pause(d, p):
    d.box(6.5, 5, 3.8, 14, 1.6)
    d.box(13.7, 5, 3.8, 14, 1.6)


def _play(d, p):
    d.poly([(8, 5), (19, 12), (8, 19)])


def _stop(d, p):
    d.box(6, 6, 12, 12, 2.6)


def _check(d, p):
    d.ring(12, 12, 8.6)
    d.lines([(7.8, 12.3), (10.8, 15.2), (16.4, 9.2)])


def _warn(d, p):
    d.lines([(12, 3.8), (21, 19.5), (3, 19.5)], closed=True)
    grow = 1.0 + 0.12 * _ease(p) if p else 1.0
    d.line(12, 9.5, 12, 13.8)
    d.disc(12, 16.7, 1.3 * grow)


def _light(d, p):
    d.arc(12, 10, 5.6, math.pi * 0.72, math.pi * 0.28)
    d.lines([(8.6, 14.4), (9.6, 17), (14.4, 17), (15.4, 14.4)])
    d.line(10, 20, 14, 20)
    reach = 1.2 + 1.0 * _ease(p) if p else 1.8
    for a in (-90, -45, -135, 0, 180):
        r = math.radians(a)
        d.line(12 + math.cos(r) * 7.8, 10 + math.sin(r) * 7.8,
               12 + math.cos(r) * (7.8 + reach), 10 + math.sin(r) * (7.8 + reach), 1.7)


def _fan(d, p):
    for i in range(3):
        a = p * TAU + i * TAU / 3
        cx, cy = 12 + math.cos(a) * 5.0, 12 + math.sin(a) * 5.0
        pts = []
        for j in range(16):
            t = j * TAU / 16
            ex, ey = math.cos(t) * 5.0, math.sin(t) * 2.6
            r = a + 0.5
            pts.append((cx + ex * math.cos(r) - ey * math.sin(r), cy + ex * math.sin(r) + ey * math.cos(r)))
        d.poly(pts)
    d.disc(12, 12, 2.6)


def _speaker(d, p):
    d.poly([(3.5, 9), (7.5, 9), (12.5, 4.5), (12.5, 19.5), (7.5, 15), (3.5, 15)])
    for i, r in enumerate((4.2, 7.6)):
        if p:
            d.m.alpha = max(0.15, min(1.0, 1.0 - abs(((p * 2) % 2) - (i + 0.5))))
        d.arc(13, 12, r, -math.pi * 0.28, math.pi * 0.28)
        d.m.alpha = 1.0


def _moon(d, p):
    d.disc(12, 12, 8)
    d.m.sub = True
    d.disc(16, 8.5, 7)
    d.m.sub = False


def _phone(d, p):
    d.box(7, 2.5, 10, 19, 2.6)
    d.m.sub = True
    d.box(8.9, 4.4, 6.2, 15.2, 1.2)
    d.m.sub = False
    d.line(10.8, 18.2, 13.2, 18.2, 1.4)


def _spool(d, p):
    d.ring(12, 12, 8.6)
    d.ring(12, 12, 2.5, 1.8)
    for i in range(3):
        a = p * TAU + i * TAU / 3
        d.line(12 + math.cos(a) * 3.6, 12 + math.sin(a) * 3.6, 12 + math.cos(a) * 7.2, 12 + math.sin(a) * 7.2, 1.8)


def _spark(d, p):
    k = 1.0 - 0.18 * _ease(p) if p else 1.0
    r, n = 9 * k, 2.2 * k
    d.poly([(12, 12 - r), (12 + n, 12 - n), (12 + r, 12), (12 + n, 12 + n), (12, 12 + r), (12 - n, 12 + n),
            (12 - r, 12), (12 - n, 12 - n)])
    d.disc(19, 5, 1.4 * (2 - k))


def _mix(d, p):
    d.ring(9, 10, 5.6)
    d.ring(15, 10, 5.6)
    d.ring(12, 15, 5.6)


def _palette(d, p):
    d.arc(12, 12, 8.6, math.pi * 0.62, math.pi * 0.38)
    d.arc(15.5, 17.3, 2.3, math.pi * 1.25, math.pi * 0.45)
    for x, y in ((8, 10), (11.5, 7), (15.5, 8.5)):
        d.disc(x, y, 1.6)


def _layers(d, p):
    lift = 1.6 * _ease(p) if p else 0.0
    for i, y in enumerate((15.5, 11.5)):
        d.lines([(4, y), (12, y + 4), (20, y)], w=1.8)
    d.lines([(4, 8 - lift), (12, 4 - lift), (20, 8 - lift), (12, 12 - lift)], closed=True)


def _eye(d, p):
    d.arc(12, 19, 11, math.pi * 1.2, math.pi * 1.8)
    d.arc(12, 5, 11, math.pi * 0.2, math.pi * 0.8)
    dx = 1.6 * math.sin(p * TAU) if p else 0.0
    d.disc(12 + dx, 12, 2.9)


def _queue(d, p):
    for i in range(3):
        d.line(4, 6 + i * 5, 13, 6 + i * 5)
    shift = 1.2 * _ease(p) if p else 0.0
    d.poly([(15.5 + shift, 12), (21 + shift, 15.5), (15.5 + shift, 19)])


def _note(d, p):
    d.lines([(5, 4), (19, 4), (19, 14), (14, 20), (5, 20)], closed=True)
    d.lines([(19, 14), (14, 14), (14, 20)], w=1.6)
    d.line(8.5, 8.5, 15.5, 8.5, 1.7)
    d.line(8.5, 12, 13, 12, 1.7)


def _axes(d, p):
    d.ring(12, 12, 6.5)
    d.disc(12, 12, 1.8)
    for a, b, c2, e in ((12, 2.5, 12, 5.5), (12, 18.5, 12, 21.5), (2.5, 12, 5.5, 12), (18.5, 12, 21.5, 12)):
        d.line(a, b, c2, e)


def _bell(d, p):
    sw = math.sin(p * TAU) * 0.18 if p else 0.0
    cx = 12 + sw * 6
    d.arc(cx, 11, 6, math.pi, 0)
    d.lines([(cx - 6, 11), (cx - 6.5, 16.5), (4.5, 17.5), (19.5, 17.5), (cx + 6.5, 16.5), (cx + 6, 11)])
    d.arc(12, 19, 2.2, 0, math.pi)


def _wifi(d, p):
    for i, r in enumerate((4.5, 8.5, 12.5)):
        if p:
            d.m.alpha = 1.0 if (p * 3) % 3 >= i else 0.3
        d.arc(12, 19.5, r, math.pi * 1.25, math.pi * 1.75)
        d.m.alpha = 1.0
    d.disc(12, 19, 1.7)


def _u1_model():
    """Points and edges of a simple U1: the cube frame, the bed, the gantry and four parked heads at the back."""
    pts, edges = [], []

    def box(x0, y0, z0, x1, y1, z1):
        base = len(pts)
        for z in (z0, z1):
            for y in (y0, y1):
                for x in (x0, x1):
                    pts.append((x, y, z))
        for a, b in ((0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)):
            edges.append((base + a, base + b))
    box(-1, -1, -1, 1, 1, 1)                     # frame
    box(-0.8, 0.25, -0.8, 0.8, 0.3, 0.8)         # bed
    box(-0.95, -0.55, -0.12, 0.95, -0.5, 0.12)   # gantry beam
    box(-0.15, -0.62, -0.18, 0.15, -0.35, 0.18)  # the head in use
    for i in range(4):                           # four heads parked at the back
        x = -0.75 + i * 0.5
        box(x - 0.12, -0.85, 0.82, x + 0.12, -0.6, 0.95)
    return pts, edges


_MODEL = _u1_model()


def printer(cv, cx, cy, size, angle, frame_colour, accent, grow=0.0, tilt=0.45):
    """Draw the wireframe U1 turned by `angle` radians, with a part on its bed `grow` (0 to 1) printed."""
    pts, edges = _MODEL
    ca, sa, ct, st = math.cos(angle), math.sin(angle), math.cos(tilt), math.sin(tilt)
    scale = size / 2.6

    def proj(p):
        x, y, z = p
        x, z = x * ca - z * sa, x * sa + z * ca
        y, z = y * ct - z * st, y * st + z * ct
        f = 3.2 / (3.2 + z)
        return cx + x * scale * f, cy + y * scale * f, z
    scr = [proj(p) for p in pts]
    for i, (a, b) in enumerate(edges):
        depth = (scr[a][2] + scr[b][2]) / 2
        col = accent if 12 <= i < 36 else frame_colour
        col = mix(col, (0, 0, 0), max(0.0, min(0.5, depth * 0.25)))
        cv.line(scr[a][0], scr[a][1], scr[b][0], scr[b][1], col, 2 if depth < 0.3 else 1)
    # the part on the bed: a little vase drawn as stacked rings
    rings = int(max(0.0, min(1.0, grow)) * 8)
    for r in range(rings):
        yy = 0.25 - (r + 1) * 0.06
        rad = 0.22 + 0.06 * math.sin(r * 0.7)
        prev = None
        for k in range(17):
            a = 2 * math.pi * k / 16
            q = proj((math.cos(a) * rad, yy, math.sin(a) * rad))
            if prev:
                cv.line(prev[0], prev[1], q[0], q[1], accent, 1)
            prev = q


def boot(cv, look_colours, t, version=""):
    """One frame of the start-up screen at `t` seconds: the U1 turning, a part growing and the name."""
    top, bottom, text, accent, muted = look_colours
    cv.gradient(0, 0, cv.w, cv.h, top, bottom)
    size = min(cv.w, cv.h) * 0.5
    printer(cv, cv.w / 2, cv.h * 0.36, size, t * 1.1, mix(text, bottom, 0.25), accent, grow=(t / 3.0) % 1.0)
    cv.text_center(cv.w / 2, cv.h - 70, "Deja Vu1", text, "title")
    dots = "." * (1 + int(t * 2) % 3)
    cv.text_center(cv.w / 2, cv.h - 40, "Starting" + dots, muted, "small")
    if version:
        cv.text_right(cv.w - 8, cv.h - 22, version, muted, "small")

