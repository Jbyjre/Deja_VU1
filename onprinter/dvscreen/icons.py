"""
Icons drawn from lines and shapes, so they stay sharp at any size and take a look's colours. Several move:
the heater's waves rise, the fan turns, the nozzle lays down layers, the light glows. `phase` runs from 0 to 1
and loops; pass the same phase every frame and an icon holds still.

Also the start-up picture: a wireframe U1 that turns on the spot while a small print grows on its bed.
"""

import math

from . import vec
from .canvas import mix

NAMES = ("home", "files", "controls", "help", "settings", "heat", "print", "pause", "play", "stop",
         "check", "warn", "light", "fan", "speaker", "moon", "phone", "spool", "spark", "mix",
         "layers", "eye", "queue", "note", "palette", "axes", "bell", "sliders", "wifi", "nozzle",
         "bed", "back", "chev", "chev_down", "badge", "chamber", "camera", "cloud", "cloud_off",
         "hex", "tray", "pencil", "arrow_up", "arrow_down", "tri_up", "tri_down", "tri_left",
         "tri_right", "gauge", "bulb", "plus", "minus", "wifi0", "wifi1", "wifi2", "wifi3",
         "target")
# Icons whose drawing changes with the phase; the rest are drawn once per size and colour and copied.
MOVING = {
    "settings": 24, "heat": 24, "print": 32, "fan": 24, "speaker": 16, "spool": 24, "spark": 16,
    "layers": 24, "light": 16, "warn": 16, "controls": 24, "eye": 24, "queue": 16, "bell": 16,
    "wifi": 16, "check": 1, "nozzle": 16, "bed": 24, "chamber": 24, "wifi1": 16, "wifi2": 16,
    "wifi3": 16, "gauge": 24, "bulb": 16
}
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
    d.poly([(nx - 4.5, 3), (nx + 4.5, 3), (nx + 4.5, 7), (nx + 1.6, 10.5), (nx - 1.6, 10.5),
            (nx - 4.5, 7)])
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
        d.line(12 + math.cos(a) * 7.0, 12 + math.sin(a) * 7.0, 12 + math.cos(a) * 8.8,
               12 + math.sin(a) * 8.8, 3.8)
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
            pts.append((cx + ex * math.cos(r) - ey * math.sin(r),
                        cy + ex * math.sin(r) + ey * math.cos(r)))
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
        d.line(12 + math.cos(a) * 3.6, 12 + math.sin(a) * 3.6, 12 + math.cos(a) * 7.2,
               12 + math.sin(a) * 7.2, 1.8)


def _spark(d, p):
    k = 1.0 - 0.18 * _ease(p) if p else 1.0
    r, n = 9 * k, 2.2 * k
    d.poly([(12, 12 - r), (12 + n, 12 - n), (12 + r, 12), (12 + n, 12 + n), (12, 12 + r),
            (12 - n, 12 + n), (12 - r, 12), (12 - n, 12 - n)])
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
    for a, b, c2, e in ((12, 2.5, 12, 5.5), (12, 18.5, 12, 21.5), (2.5, 12, 5.5, 12), (18.5, 12,
                                                                                       21.5, 12)):
        d.line(a, b, c2, e)


def _bell(d, p):
    sw = math.sin(p * TAU) * 0.18 if p else 0.0
    cx = 12 + sw * 6
    d.arc(cx, 11, 6, math.pi, 0)
    d.lines([(cx - 6, 11), (cx - 6.5, 16.5), (4.5, 17.5), (19.5, 17.5), (cx + 6.5, 16.5),
             (cx + 6, 11)])
    d.arc(12, 19, 2.2, 0, math.pi)


def _wifi(d, p):
    for i, r in enumerate((4.5, 8.5, 12.5)):
        if p:
            d.m.alpha = 1.0 if (p * 3) % 3 >= i else 0.3
        d.arc(12, 19.5, r, math.pi * 1.25, math.pi * 1.75)
        d.m.alpha = 1.0
    d.disc(12, 19, 1.7)


def _nozzle(d, p):
    # the heater block and nozzle; while it heats a drop of warmth slides down and fades at the tip
    d.box(6.5, 3.5, 11, 7, 1.6)
    d.lines([(8.5, 10.5), (10.6, 16), (13.4, 16), (15.5, 10.5)])
    d.line(11, 18.2, 13, 18.2, 2.4)
    if p:
        y = 17 + 5 * _ease_out(p)
        d.m.alpha = max(0.0, 1.0 - p)
        d.disc(12, y + 1.2, 1.4)
        d.m.alpha = 1.0


def _bed(d, p):
    # the build plate, with heat rising off it while the bed warms
    d.box(2.5, 16.5, 19, 3.6, 1.4)
    d.line(5, 22, 19, 22, 1.6)
    for i, x in enumerate((7, 12, 17)):
        pts = []
        for j in range(6):
            yy = 14 - j * 1.8
            off = math.sin((j / 5.0) * TAU * 0.8 - p * TAU + i * 0.9) * (1.3 if p else 0.9)
            pts.append((x + off, yy))
        d.lines(pts, w=1.7)


# -- the stock screen's icons: lines on the same 24 grid, drawn the way Snapmaker's own are (thin, round, plain) -------
def _frame(d, x, y, w, h, r, t):
    """A rounded outline: the box, then the same box a stroke smaller cut out of it."""
    d.box(x, y, w, h, r)
    d.m.sub = True
    d.box(x + t, y + t, w - 2 * t, h - 2 * t, max(0.4, r - t))
    d.m.sub = False


def _back(d, p):
    d.lines([(15, 5), (8, 12), (15, 19)], w=2.2)


def _chev(d, p):
    d.lines([(9, 5), (16, 12), (9, 19)], w=2.0)


def _chev_down(d, p):
    d.lines([(5, 9), (12, 16), (19, 9)], w=2.0)


def _badge(d, p):
    # the toolhead badge: a shield, flat on top, with the head's number written over it by the caller
    d.lines([(5.5, 3.8), (18.5, 3.8), (18.5, 13), (12, 20.2), (5.5, 13)], closed=True, w=1.9)


def _chamber(d, p):
    # the enclosure: a rounded box with heat rising inside it while it warms
    _frame(d, 2.8, 2.8, 18.4, 18.4, 4.4, 1.9)
    for i, x in enumerate((8.2, 12, 15.8)):
        pts = []
        for j in range(5):
            yy = 16.4 - j * 2.1
            off = math.sin((j / 4.0) * TAU * 0.7 - p * TAU + i * 0.9) * (1.1 if p else 0.8)
            pts.append((x + off, yy))
        d.lines(pts, w=1.6)


def _camera(d, p):
    d.ring(12, 9.4, 6.8, 1.9)
    d.ring(12, 9.4, 2.5, 1.7)
    d.lines([(12, 16.4), (12, 19.4)])
    d.line(7.6, 20.7, 16.4, 20.7)


def _cloud(d, p):
    d.arc(7.4, 14.4, 4.0, math.pi * 0.5, math.pi * 1.5, 1.9)
    d.arc(12.2, 10.2, 5.4, math.pi * 1.05, math.pi * 1.9, 1.9)
    d.arc(17.0, 14.4, 4.0, math.pi * 1.5, math.pi * 2.5, 1.9)
    d.line(7.4, 18.4, 17.0, 18.4, 1.9)


def _cloud_off(d, p):
    _cloud(d, p)
    d.m.sub = True
    d.line(4.6, 21.2, 19.4, 3.4, 4.2)
    d.m.sub = False
    d.line(4.6, 21.2, 19.4, 3.4, 1.9)


def _hex(d, p):
    d.lines([(12 + 9.4 * math.cos(math.radians(60 * i)), 12 + 9.4 * math.sin(math.radians(60 * i)))
             for i in range(6)], closed=True, w=1.9)
    d.disc(12, 12, 2.0)


def _tray(d, p):
    _frame(d, 2.8, 4.2, 18.4, 15.6, 4.0, 1.9)
    d.lines([(8.4, 10.2), (12, 13.4), (15.6, 10.2)], w=1.8)


def _pencil(d, p):
    d.lines([(4.8, 19.4), (5.8, 15.0), (16.4, 4.4), (19.6, 7.6), (9.0, 18.2)], closed=True, w=1.7)
    d.line(13.8, 7.0, 17.0, 10.2, 1.6)


def _arrow_up(d, p):
    d.line(12, 19.5, 12, 5.2, 2.2)
    d.lines([(6, 11), (12, 5), (18, 11)], w=2.2)


def _arrow_down(d, p):
    d.line(12, 4.5, 12, 18.8, 2.2)
    d.lines([(6, 13), (12, 19), (18, 13)], w=2.2)


def _tri(d, pts):
    d.poly(pts)
    d.lines(pts, closed=True, w=2.4)


def _tri_up(d, p):
    _tri(d, [(12, 5.4), (20, 18.4), (4, 18.4)])


def _tri_down(d, p):
    _tri(d, [(12, 18.6), (20, 5.6), (4, 5.6)])


def _tri_left(d, p):
    _tri(d, [(5.4, 12), (18.4, 4), (18.4, 20)])


def _tri_right(d, p):
    _tri(d, [(18.6, 12), (5.6, 4), (5.6, 20)])


def _gauge(d, p):
    d.arc(12, 13, 8.8, math.pi * 0.78, math.pi * 0.22, 1.9)
    sway = math.sin(p * TAU) * 0.35 if p else 0.0
    a = -math.pi * 0.28 + sway
    d.line(12, 13, 12 + math.cos(a) * 6.4, 13 + math.sin(a) * 6.4, 1.9)
    d.disc(12, 13, 1.6)


def _bulb(d, p):
    d.arc(12, 10, 6.0, math.pi * 0.72, math.pi * 0.28, 1.9)
    d.lines([(8.4, 14.6), (9.4, 17.4), (14.6, 17.4), (15.6, 14.6)], w=1.9)
    d.line(10, 20.4, 14, 20.4, 1.9)
    if p:
        d.m.alpha = 0.55 + 0.45 * _ease(p)
        d.disc(12, 10, 2.2)
        d.m.alpha = 1.0


def _plus(d, p):
    d.line(12, 5, 12, 19, 2.2)
    d.line(5, 12, 19, 12, 2.2)


def _minus(d, p):
    d.line(5, 12, 19, 12, 2.2)


def _target(d, p):
    d.ring(12, 12, 8.4, 1.9)
    d.ring(12, 12, 3.6, 1.9)
    d.disc(12, 12, 0.9)


def _signal(level, d, p):
    """The Wi-Fi fan with `level` of its three arcs lit; the lit ones take turns to glow while the link is up."""
    d.disc(12, 19, 1.7)
    for i, r in enumerate((4.5, 8.5, 12.5)):
        lit = i < level
        base = 1.0 if lit else 0.28
        if lit and p:
            base = 0.62 + 0.38 * max(0.0, 1.0 - abs(((p * (level + 1)) % (level + 1)) - i - 0.5))
        d.m.alpha = base
        d.arc(12, 19.5, r, math.pi * 1.25, math.pi * 1.75)
        d.m.alpha = 1.0


def _wifi0(d, p):
    _signal(0, d, 0.0)
    d.m.sub = True
    d.line(3.6, 3.8, 20.4, 21.0, 4.2)
    d.m.sub = False
    d.line(3.6, 3.8, 20.4, 21.0, 1.9)


def _wifi1(d, p):
    _signal(1, d, p)


def _wifi2(d, p):
    _signal(2, d, p)


def _wifi3(d, p):
    _signal(3, d, p)


def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


LAYERS = 11
LAYER_SECONDS = 0.16
BUILD_START = 0.25


def build_seconds():
    """How long one part takes to print in the start-up animation, from the empty plate to the last layer."""
    return BUILD_START + LAYERS * LAYER_SECONDS


def _width(i):
    """A small vase: a wide foot, a waist and an open lip, as a share of the widest layer."""
    return (70 + 16 * math.cos(2 * math.pi * i / (LAYERS - 1) * 0.75)) / 86.0


def build(cv, cx, plate_y, scale, t, colours, nozzle=True):
    """
    A part printing layer by layer on a build plate, `t` seconds in: the nozzle sweeps each layer with an ease in and
    out, the layer grows behind it, the newest layer shows in the highlight colour and settles to grey as the next one
    starts. `colours` is (background, text, highlight). Returns how far the part is, 0 to 1.
    """
    bg, text, accent = colours
    s = scale
    plate_w = 200 * s
    grow = _ease_out(t / BUILD_START)
    pw = max(2, int(plate_w * grow))
    cv.rrect(cx - pw / 2, plate_y, pw, max(3, int(6 * s)), max(1, int(3 * s)), mix(bg, text, 0.16))
    cv.hline(int(cx - pw / 2 + 3), int(cx + pw / 2 - 3), int(plate_y), mix(bg, text, 0.30))
    grey = mix(bg, text, 0.42)
    lh, gap = max(3, int(round(7 * s))), max(1, int(round(s)))
    widest = 86 * 1.05 * s
    done_layers = (t - BUILD_START) / LAYER_SECONDS
    top = plate_y
    nozzle_at = None
    for i in range(LAYERS):
        if done_layers <= i:
            break
        y = plate_y - (i + 1) * (lh + gap)
        w = widest * _width(i)
        x0 = cx - w / 2
        part = min(1.0, done_layers - i)
        sweep = ease_in_out(part)
        finished_at = BUILD_START + (i + 1) * LAYER_SECONDS
        age = t - finished_at
        col = accent if age < 0 else mix(accent, grey, _ease_out(age / 0.5))
        if i % 2 == 0:
            lx, lw = x0, w * sweep
            tip = x0 + w * sweep
        else:
            lx, lw = x0 + w * (1 - sweep), w * sweep
            tip = x0 + w * (1 - sweep)
        if lw >= 2:
            cv.rrect(lx, y, lw, lh, min(3, lh // 2), col)
            cv.hline(int(lx + 2), int(lx + lw - 2), int(y), mix(col, text, 0.28))
        top = y
        if part < 1.0:
            nozzle_at = (tip, y)
    progress = max(0.0, min(1.0, done_layers / LAYERS))
    if nozzle:
        if nozzle_at is None and progress >= 1.0:
            away = _ease_out((t - build_seconds()) / 0.35)
            last = LAYERS - 1
            end_x = (cx + widest * _width(last) / 2 if last % 2 == 0 else cx
                     - widest * _width(last) / 2)
            nozzle_at = (end_x, top - 26 * s * away)
            fade = away
        elif nozzle_at is None:
            nozzle_at = (cx - widest * _width(0) / 2, plate_y - lh - gap)
            fade = 1.0 - grow
        else:
            fade = 0.0
        if fade < 0.98:
            _hotend(cv, nozzle_at[0], nozzle_at[1] - 1, s, mix(mix(bg, text, 0.82), bg, fade),
                    mix(mix(bg, text, 0.55), bg, fade), mix(accent, bg, fade), fade == 0.0)
    return progress


def build_loop(cv, cx, plate_y, scale, t, colours, hold=1.6):
    """build() on a loop: the part prints, rests for `hold` seconds, fades away and prints again."""
    bg, text, accent = colours
    period = build_seconds() + hold + 0.4
    tt = t % period
    k = max(0.0, min(1.0, (tt - build_seconds() - hold) / 0.4))
    return build(cv, cx, plate_y, scale, tt, (bg, mix(text, bg, k), mix(accent, bg, k)))


def _hotend(cv, x, tip_y, s, body, shade, glow, hot):
    """A hot end seen from the front: a block, a heat sink line and a tapered nozzle whose tip sits at (x, tip_y)."""
    bw, bh = 24 * s, 14 * s
    cv.rrect(x - bw / 2, tip_y - 7 * s - bh, bw, bh, max(2, int(3 * s)), body)
    cv.hline(int(x - bw / 2 + 3), int(x + bw / 2 - 3), int(tip_y - 7 * s - bh + 4 * s), shade)
    rows = max(3, int(7 * s))
    for k in range(rows):
        half = (5.0 - 3.6 * k / max(1, rows - 1)) * s
        cv.hline(int(round(x - half)), int(round(x + half)) + 1, int(tip_y - rows + k), body)
    if hot:
        cv.disc(x, tip_y + 1, max(1.5, 2.2 * s), glow)
