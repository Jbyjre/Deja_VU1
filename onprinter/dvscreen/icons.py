"""
Icons drawn from lines and shapes, so they stay sharp at any size and take a look's colours. Several move:
the heater's waves rise, the fan turns, the nozzle lays down layers, the light glows. `phase` runs from 0 to 1
and loops; pass the same phase every frame and an icon holds still.

Also the start-up picture: a wireframe U1 that turns on the spot while a small print grows on its bed.
"""

import math

from .canvas import mix

NAMES = ("home", "files", "controls", "help", "settings", "heat", "print", "pause", "play", "stop", "check",
         "warn", "light", "fan", "speaker", "moon", "phone", "spool", "spark", "mix", "layers", "eye")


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


def draw(cv, name, cx, cy, size, c, phase=0.0, bg=None):
    """Draw icon `name` centred on (cx, cy), about `size` pixels across."""
    fn = globals().get("_" + name)
    if fn:
        fn(cv, cx, cy, size / 2.0, c, phase % 1.0, bg)


def _t(s):
    return max(2, int(round(s / 6)))


def _home(cv, x, y, s, c, p, bg):
    t = _t(s)
    cv.line(x - s, y - s * 0.05, x, y - s * 0.9, c, t)
    cv.line(x, y - s * 0.9, x + s, y - s * 0.05, c, t)
    cv.line(x - s * 0.7, y - s * 0.25, x - s * 0.7, y + s * 0.8, c, t)
    cv.line(x + s * 0.7, y - s * 0.25, x + s * 0.7, y + s * 0.8, c, t)
    cv.line(x - s * 0.7, y + s * 0.8, x + s * 0.7, y + s * 0.8, c, t)
    cv.fill(int(x - s * 0.2), int(y + s * 0.2), max(2, int(s * 0.4)), int(s * 0.6), c)


def _files(cv, x, y, s, c, p, bg):
    # a print: nozzle over a part, the same shape as the Print tab
    _print(cv, x, y, s, c, p, bg)


def _controls(cv, x, y, s, c, p, bg):
    t = _t(s)
    for i, k in enumerate((0.35, 0.75, 0.5)):
        yy = y - s * 0.6 + i * s * 0.6
        cv.line(x - s * 0.9, yy, x + s * 0.9, yy, c, max(1, t - 1))
        cv.circle(x - s * 0.9 + k * s * 1.8, yy, max(2, s * 0.22), c)


def _help(cv, x, y, s, c, p, bg):
    t = _t(s)
    cv.ring_outline(x, y, s * 0.85, c, t)
    cv.line(x - s * 0.3, y - s * 0.3, x - s * 0.1, y - s * 0.5, c, t)
    cv.line(x - s * 0.1, y - s * 0.5, x + s * 0.2, y - s * 0.45, c, t)
    cv.line(x + s * 0.2, y - s * 0.45, x + s * 0.3, y - s * 0.2, c, t)
    cv.line(x + s * 0.3, y - s * 0.2, x, y + s * 0.05, c, t)
    cv.line(x, y + s * 0.05, x, y + s * 0.2, c, t)
    cv.fill(int(x - t / 2), int(y + s * 0.4), t, t, c)


def _settings(cv, x, y, s, c, p, bg):
    t = _t(s)
    spin = p * math.pi / 4
    for i in range(8):
        a = spin + i * math.pi / 4
        cv.line(x + math.cos(a) * s * 0.55, y + math.sin(a) * s * 0.55, x + math.cos(a) * s * 0.95,
                y + math.sin(a) * s * 0.95, c, t + 1)
    cv.ring_outline(x, y, s * 0.6, c, t)
    cv.ring_outline(x, y, s * 0.25, c, max(1, t - 1))


def _heat(cv, x, y, s, c, p, bg):
    t = _t(s)
    cv.fill(int(x - s), int(y + s * 0.65), int(2 * s), t, c)
    for i in (-1, 0, 1):
        bx = x + i * s * 0.55
        for k in range(10):
            f0, f1 = k / 10.0, (k + 1) / 10.0
            y0, y1 = y + s * 0.45 - f0 * s * 1.35, y + s * 0.45 - f1 * s * 1.35
            w0 = math.sin((f0 + p) * 2 * math.pi) * s * 0.16
            w1 = math.sin((f1 + p) * 2 * math.pi) * s * 0.16
            cv.line(bx + w0, y0, bx + w1, y1, c, max(1, t - 1))


def _print(cv, x, y, s, c, p, bg):
    t = _t(s)
    # the hot end, gliding left and right while it lays a layer
    hx = x + math.sin(p * 2 * math.pi) * s * 0.35
    cv.fill(int(hx - s * 0.35), int(y - s), int(s * 0.7), int(s * 0.55), c)
    tri(cv, [(hx - s * 0.22, y - s * 0.45), (hx + s * 0.22, y - s * 0.45), (hx, y - s * 0.15)], c)
    layers = 1 + int(p * 3) % 3
    for i in range(3):
        yy = y + s * 0.75 - i * (t + 2)
        w = s * (0.9 - i * 0.15)
        cv.fill(int(x - w), int(yy), int(2 * w), t, c if i < layers else mix(c, bg or c, 0.65))


def _pause(cv, x, y, s, c, p, bg):
    w = max(2, s * 0.32)
    cv.rrect(x - s * 0.55, y - s * 0.8, w, s * 1.6, 2, c)
    cv.rrect(x + s * 0.55 - w, y - s * 0.8, w, s * 1.6, 2, c)


def _play(cv, x, y, s, c, p, bg):
    tri(cv, [(x - s * 0.55, y - s * 0.85), (x - s * 0.55, y + s * 0.85), (x + s * 0.85, y)], c)


def _stop(cv, x, y, s, c, p, bg):
    cv.rrect(x - s * 0.7, y - s * 0.7, s * 1.4, s * 1.4, 3, c)


def _check(cv, x, y, s, c, p, bg):
    t = _t(s) + 1
    cv.line(x - s * 0.8, y, x - s * 0.25, y + s * 0.6, c, t)
    cv.line(x - s * 0.25, y + s * 0.6, x + s * 0.85, y - s * 0.65, c, t)


def _warn(cv, x, y, s, c, p, bg):
    t = _t(s)
    pts = [(x, y - s * 0.95), (x + s, y + s * 0.8), (x - s, y + s * 0.8)]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        cv.line(a[0], a[1], b[0], b[1], c, t)
    cv.line(x, y - s * 0.35, x, y + s * 0.25, c, t)
    cv.fill(int(x - t / 2), int(y + s * 0.45), t, t, c)


def _light(cv, x, y, s, c, p, bg):
    t = _t(s)
    cv.ring_outline(x, y - s * 0.2, s * 0.5, c, t)
    cv.fill(int(x - s * 0.25), int(y + s * 0.4), int(s * 0.5), t, c)
    cv.fill(int(x - s * 0.18), int(y + s * 0.6), int(s * 0.36), t, c)
    glow = 0.55 + 0.45 * math.sin(p * 2 * math.pi)
    for i in range(5):
        a = math.pi + i * math.pi / 4
        r0, r1 = s * 0.7, s * (0.7 + 0.3 * glow)
        cv.line(x + math.cos(a) * r0, y - s * 0.2 + math.sin(a) * r0, x + math.cos(a) * r1,
                y - s * 0.2 + math.sin(a) * r1, c, max(1, t - 1))


def _fan(cv, x, y, s, c, p, bg):
    t = _t(s)
    for i in range(3):
        a = p * 2 * math.pi + i * 2 * math.pi / 3
        tip = (x + math.cos(a) * s * 0.85, y + math.sin(a) * s * 0.85)
        side = (x + math.cos(a + 0.9) * s * 0.45, y + math.sin(a + 0.9) * s * 0.45)
        tri(cv, [(x, y), tip, side], c)
    cv.circle(x, y, max(2, s * 0.16), bg or c)
    cv.ring_outline(x, y, s * 0.98, c, max(1, t - 1))


def _speaker(cv, x, y, s, c, p, bg):
    t = _t(s)
    cv.fill(int(x - s * 0.9), int(y - s * 0.3), int(s * 0.4), int(s * 0.6), c)
    tri(cv, [(x - s * 0.5, y - s * 0.3), (x - s * 0.1, y - s * 0.8), (x - s * 0.1, y + s * 0.8)], c)
    tri(cv, [(x - s * 0.5, y - s * 0.3), (x - s * 0.5, y + s * 0.3), (x - s * 0.1, y + s * 0.8)], c)
    for i, r in enumerate((0.45, 0.8)):
        if p and (p * 2) % 2 < i:
            continue
        for k in range(-3, 4):
            a = k * 0.22
            cv.fill(int(x + math.cos(a) * s * r), int(y + math.sin(a) * s * r), max(1, t - 1), max(1, t - 1), c)


def _moon(cv, x, y, s, c, p, bg):
    cv.circle(x, y, s * 0.85, c)
    if bg is not None:
        cv.circle(x + s * 0.4, y - s * 0.3, s * 0.7, bg)


def _phone(cv, x, y, s, c, p, bg):
    t = _t(s)
    pts = [(x - s * 0.5, y - s), (x + s * 0.5, y - s), (x + s * 0.5, y + s), (x - s * 0.5, y + s)]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        cv.line(a[0], a[1], b[0], b[1], c, t)
    cv.fill(int(x - t), int(y + s * 0.7), 2 * t, t, c)


def _spool(cv, x, y, s, c, p, bg):
    t = _t(s)
    cv.ring_outline(x, y, s * 0.9, c, t)
    cv.ring_outline(x, y, s * 0.55, c, max(1, t - 1))
    cv.circle(x, y, s * 0.2, c)
    a = p * 2 * math.pi
    cv.line(x + math.cos(a) * s * 0.2, y + math.sin(a) * s * 0.2, x + math.cos(a) * s * 0.55,
            y + math.sin(a) * s * 0.55, c, max(1, t - 1))


def _spark(cv, x, y, s, c, p, bg):
    """Your AI: a four-point star with a small one beside it that twinkles."""
    t = _t(s)
    k = 0.75 + 0.25 * math.sin(p * 2 * math.pi)
    tri(cv, [(x - s * 0.2, y + s * 0.1), (x - s * 0.2 - s * 0.18, y + s * 0.1), (x - s * 0.2 - s * 0.09, y - s * 0.75)], c)
    tri(cv, [(x - s * 0.2, y + s * 0.1), (x - s * 0.38, y + s * 0.1), (x - s * 0.29, y + s * 0.95)], c)
    tri(cv, [(x - s * 0.29, y + s * 0.01), (x - s * 0.29, y + s * 0.19), (x - s * 1.0, y + s * 0.1)], c)
    tri(cv, [(x - s * 0.29, y + s * 0.01), (x - s * 0.29, y + s * 0.19), (x + s * 0.42, y + s * 0.1)], c)
    cv.line(x + s * 0.55, y - s * 0.9 * k, x + s * 0.55, y - s * 0.2 * k, c, max(1, t - 1))
    cv.line(x + s * 0.2, y - s * 0.55, x + s * 0.9, y - s * 0.55, c, max(1, t - 1))


def _mix(cv, x, y, s, c, p, bg):
    """Mix looks: three overlapping rounded cards, one sliding."""
    off = math.sin(p * 2 * math.pi) * s * 0.12
    for i, k in enumerate((-0.45, 0.0, 0.45)):
        col = c if i == 1 else mix(c, bg or c, 0.45)
        cv.rrect(x + k * s - s * 0.45 + (off if i == 2 else 0), y - s * 0.75 + abs(k) * s * 0.3, s * 0.9, s * 1.4, 3,
                 col)


def _layers(cv, x, y, s, c, p, bg):
    t = _t(s)
    for i in range(3):
        yy = y + s * 0.6 - i * s * 0.55
        cv.line(x - s * 0.9, yy, x, yy - s * 0.3, c, t)
        cv.line(x, yy - s * 0.3, x + s * 0.9, yy, c, t)


def _eye(cv, x, y, s, c, p, bg):
    t = _t(s)
    for k in range(12):
        a0, a1 = math.pi * k / 12, math.pi * (k + 1) / 12
        cv.line(x - s * math.cos(a0), y - s * 0.6 * math.sin(a0), x - s * math.cos(a1), y - s * 0.6 * math.sin(a1),
                c, t)
        cv.line(x - s * math.cos(a0), y + s * 0.6 * math.sin(a0), x - s * math.cos(a1), y + s * 0.6 * math.sin(a1),
                c, t)
    cv.circle(x + math.sin(p * 2 * math.pi) * s * 0.2, y, s * 0.3, c)


# -- the start-up picture ---------------------------------------------------------------------------------------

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

