"""Holds the paths print_preview reads, in two flat arrays per kind: 24 bytes a
point and 40 bytes a path. As Python tuples a point costs about 150 bytes,
which made a file of a gigabyte impossible.

`Kept(tol)` thins each path to a tolerance as it arrives, or keeps every point
with tol None. `rethin` thins them all again when a kind outgrows its share. If
the loosest tolerance isn't enough, `thin_layers` keeps every second, fourth,
eighth... layer.
"""

import math
from array import array


def thin(points, tol):
    """Drop points that sit on the line between their neighbours (within tol).
    Points are (x, y, ...)."""
    if len(points) <= 2:
        return points
    out = [points[0]]
    for i in range(1, len(points) - 1):
        a, b, p = out[-1], points[i + 1], points[i]
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length < 1e-9:
            dist = math.hypot(p[0] - a[0], p[1] - a[1])
        else:
            dist = abs(dx * (a[1] - p[1]) - dy * (a[0] - p[0])) / length
        if dist > tol:
            out.append(p)
    out.append(points[-1])
    return out


class Kept:
    """The paths of one kind, as flat arrays. Each path is a head row (tool,
    layer, object, first point, points) and its points."""

    HEAD = 5

    def __init__(self, tol=None):
        # None: raw points; else every stored path was thinned to this tolerance (mm)
        self.tol = tol
        self.heads = array("q")
        self.pts = array("d")
        self.points = 0
        # only the paths of every step-th layer (by the order the layers were
        # met) are kept
        self.step = 1

    def add(self, tool, layer, obj, pts):
        """Keep one finished path. A path thinned down to a single point is
        dropped: nothing can be drawn from it."""
        if self.step > 1 and layer % self.step:
            return
        if self.tol is not None:
            pts = thin(pts, self.tol)
            if len(pts) < 2:
                return
        self.heads.extend((tool, layer, obj, self.points, len(pts)))
        for x, y, t in pts:
            self.pts.extend((x, y, t))
        self.points += len(pts)

    def thin_layers(self, step):
        """Keep only the paths of every step-th layer, from now on too."""
        old_heads, old_pts = self.heads, self.pts
        self.heads, self.pts, self.points = array("q"), array("d"), 0
        self.step = step
        for i in range(0, len(old_heads), self.HEAD):
            tool, layer, obj, start, count = old_heads[i:i + self.HEAD]
            if layer % step:
                continue
            self.heads.extend((tool, layer, obj, self.points, count))
            self.pts.extend(old_pts[start * 3:(start + count) * 3])
            self.points += count

    def clear(self):
        self.heads, self.pts, self.points = array("q"), array("d"), 0

    def paths(self):
        """Every path in the order it was kept, as (tool, layer, object, [(x, y, t), ...])."""
        heads, flat = self.heads, self.pts
        for i in range(0, len(heads), self.HEAD):
            tool, layer, obj, start, count = heads[i:i + self.HEAD]
            seg = flat[start * 3:(start + count) * 3]
            yield tool, layer, obj, list(zip(seg[0::3], seg[1::3], seg[2::3]))

    def rethin(self, tol):
        """Thin every stored path to a looser tolerance and use it from now on."""
        old_heads, old_pts = self.heads, self.pts
        self.heads, self.pts, self.points = array("q"), array("d"), 0
        self.tol = tol
        for i in range(0, len(old_heads), self.HEAD):
            tool, layer, obj, start, count = old_heads[i:i + self.HEAD]
            seg = old_pts[start * 3:(start + count) * 3]
            self.add(tool, layer, obj, list(zip(seg[0::3], seg[1::3], seg[2::3])))
