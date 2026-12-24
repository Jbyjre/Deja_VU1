"""
A quiet field of dots that pulls toward a finger like gravity and swings back when it lets go.

The dots sit on a grid in the wall's colours. While a finger is down, every dot within reach is drawn toward it (the
nearer, the harder), the dots near it swell a little and take the highlight colour, and a dragging finger takes the pull
along with it. Each dot is a spring: let go and they swing back past their places and settle. Flat colours only: no glow,
no blur. When every dot is back in place and nothing touches the screen the field stops, so an idle screen draws nothing.

The same dots, at rest, are painted into the wall once (walls.py), so the picture does not jump when the field settles.
"""

import math

from . import vec
from .canvas import mix

SPACING = 24
BASE_R = 1.6            # a dot at rest
MAX_R = 3.4             # a dot drawn all the way in
REACH = 150.0           # how far from the finger the pull reaches, in pixels
PULL = 2600.0           # the pull at the finger, pixels a second squared
OMEGA = 9.0             # how fast a dot springs back, radians a second
DAMPING = 0.30          # below 1 so they swing past their place before they settle
SETTLE = 0.12


def rest_points(w, h, spacing=SPACING):
    """The dots' resting places: a grid that covers the screen, centred."""
    cols, rows = int(w // spacing) + 1, int(h // spacing) + 1
    ox, oy = (w - (cols - 1) * spacing) / 2.0, (h - (rows - 1) * spacing) / 2.0
    return [(ox + i * spacing, oy + j * spacing) for j in range(rows) for i in range(cols)]


def draw_dot(cv, x, y, r, colour):
    m = vec.disc(r)
    cv.blend_mask(m, int(round(x - m.w / 2.0)), int(round(y - m.h / 2.0)), colour)


class Field:
    def __init__(self, w=480, h=320):
        self.w, self.h = w, h
        self.rest = rest_points(w, h)
        n = len(self.rest)
        self.dx, self.dy = [0.0] * n, [0.0] * n
        self.vx, self.vy = [0.0] * n, [0.0] * n
        self.well = None            # (x, y) while a finger is down
        self.at = None              # when the field was last stepped
        self.moving = False

    # -- the finger -----------------------------------------------------------------------------------------------
    def touch(self, kind, x, y, now):
        """kind is 'down', 'move' or 'up', as the touch panel reports it."""
        if kind in ("down", "move"):
            self.well = (float(x), float(y))
            if self.at is None or kind == "down":
                self.at = now
        else:
            self.well = None
        self.moving = True

    def active(self):
        return self.well is not None or self.moving

    # -- the physics ------------------------------------------------------------------------------------------------
    def step(self, now):
        """Move the dots on to `now`. Returns True while anything is still moving."""
        if self.at is None:
            self.at = now
            return self.active()
        dt = max(0.0, min(now - self.at, 0.1))
        self.at = now
        if dt <= 0.0 and not self.well:
            return self.moving
        n = max(1, int(math.ceil(dt / 0.02)))
        h = dt / n
        k, c = OMEGA * OMEGA, 2.0 * DAMPING * OMEGA
        wx = wy = None
        if self.well:
            wx, wy = self.well
        settled = True
        for _ in range(n):
            for i, (px, py) in enumerate(self.rest):
                x, y = px + self.dx[i], py + self.dy[i]
                ax = -k * self.dx[i] - c * self.vx[i]
                ay = -k * self.dy[i] - c * self.vy[i]
                if wx is not None:
                    rx, ry = wx - x, wy - y
                    d2 = rx * rx + ry * ry
                    if d2 < REACH * REACH:
                        d = math.sqrt(d2) or 1e-6
                        pull = PULL * (1.0 - d / REACH) ** 2 * min(1.0, d / 16.0)
                        ax += pull * rx / d
                        ay += pull * ry / d
                self.vx[i] += ax * h
                self.vy[i] += ay * h
                self.dx[i] += self.vx[i] * h
                self.dy[i] += self.vy[i] * h
        for i in range(len(self.rest)):
            if (abs(self.dx[i]) > SETTLE or abs(self.dy[i]) > SETTLE or abs(self.vx[i]) > 0.4
                    or abs(self.vy[i]) > 0.4):
                settled = False
                break
        if settled and not self.well:
            self.dx = [0.0] * len(self.rest)
            self.dy = [0.0] * len(self.rest)
            self.vx = [0.0] * len(self.rest)
            self.vy = [0.0] * len(self.rest)
            self.moving = False
        return self.active()

    # -- the drawing ------------------------------------------------------------------------------------------------
    def draw(self, cv, quiet, lit):
        """Every dot, in `quiet` at rest and moving toward `lit` as it is drawn in."""
        for i, (px, py) in enumerate(self.rest):
            ex, ey = self.dx[i], self.dy[i]
            pulled = min(1.0, math.hypot(ex, ey) / 22.0)
            draw_dot(cv, px + ex, py + ey, BASE_R + (MAX_R - BASE_R) * pulled,
                     mix(quiet, lit, 0.75 * pulled) if pulled > 0.02 else quiet)
