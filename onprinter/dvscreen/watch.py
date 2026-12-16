"""
Two ways the printer keeps a working screen when Deja Vu1's has trouble.

Heartbeat: the screen writes the time into a small file every few seconds. The launcher (scripts/gui-launcher.sh)
stops a screen whose heartbeat has gone quiet, counts that as a crash and, after three, starts Snapmaker's screen.

CornerHold: holding any corner of the screen for eight seconds asks for Snapmaker's screen. Any corner, so a touch
panel whose axes are set the wrong way round, which would leave every button out of reach, still finds one.
"""

import os


class Heartbeat:
    def __init__(self, path, every=5.0):
        self.path = path
        self.every = every
        self.last = 0.0

    def beat(self, now):
        if not self.path or now - self.last < self.every:
            return False
        self.last = now
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w") as fh:
                fh.write("%d\n" % now)
            os.replace(tmp, self.path)
        except OSError:
            return False
        return True


class CornerHold:
    HOLD_S = 8.0
    HINT_S = 3.0

    def __init__(self, w, h, size=56):
        self.w, self.h, self.size = w, h, size
        self.since = None

    def in_corner(self, x, y):
        near_x = x < self.size or x >= self.w - self.size
        near_y = y < self.size or y >= self.h - self.size
        return near_x and near_y

    def feed(self, kind, x, y, now):
        if kind == "down":
            self.since = now if self.in_corner(x, y) else None
        elif kind == "up" or (kind == "move" and not self.in_corner(x, y)):
            self.since = None

    def state(self, now):
        """None while nothing is held, "hint" after a few seconds, "go" once the hold is long enough."""
        if self.since is None:
            return None
        held = now - self.since
        if held >= self.HOLD_S:
            return "go"
        return "hint" if held >= self.HINT_S else None
