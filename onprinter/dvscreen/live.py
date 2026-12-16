"""
The live twin: a 3D drawing of the U1 whose head moves where the printer's head moves and whose print grows where the
print really is.

What is exact, and why:
- the head is drawn at the position the printer reports (asked for several times a second while this shows) and glides
  between two readings, so it is never ahead of or behind the machine by more than a short glide;
- the print is the file's own toolpath (gtrack.py) up to the piece of path nearest the head, so it is always the part of the
  file the head has laid, not a guess from the percentage;
- the bed lowers as the print grows, as the U1's does: the printed part is drawn once in the bed's own frame and moved down
  by the bed's travel, so nothing has to be drawn again layer by layer.

Drawing: the machine's body and the docked heads are drawn once per bed height into a picture; each frame copies that
picture, lays the print over it (a bitwise select, one row at a time) and draws the moving gantry and head on top with
smooth edges. A frame costs a few milliseconds, so the screen can show it a few times a second on the printer.
"""

import math

from . import twin
from .canvas import Canvas, rgb

NOZZLE_Z = 298.0                      # the nozzle tip's height above the floor; the bed comes up to it
HEAD_BOTTOM = NOZZLE_Z + 12.0
VIEWS = {"corner": (-0.55, 0.92), "front": (0.0, 0.80), "side": (-1.15, 0.86)}
FRAME_DOWN = 150.0                    # how far below the nozzle the picture reaches (the bed goes down as the print grows)
VIEW_ORDER = ("corner", "front", "side")
SPEED = 14.0                          # how quickly the drawn head catches up with a reading (1 / seconds)
CHUNK = 3500                          # pieces of print drawn in one frame, so a long print builds up over a second or two
GREY = (150, 150, 156)


def fill_poly_aa(cv, pts, colour):
    """Fill a convex polygon with smooth edges: four sub-rows a pixel row, the covered share of the edge pixels blended."""
    ys = [p[1] for p in pts]
    top, bottom = max(cv.clip[1], int(math.floor(min(ys)))), min(cv.clip[3] - 1, int(math.ceil(max(ys))))
    n = len(pts)
    edges = [(pts[i], pts[(i + 1) % n]) for i in range(n)]
    cx0, cx1 = cv.clip[0], cv.clip[2]
    for row in range(top, bottom + 1):
        spans = []
        for sub in range(4):
            yc = row + (sub + 0.5) / 4.0
            lo, hi = 1e9, -1e9
            for (ax, ay), (bx, by) in edges:
                if (ay <= yc < by) or (by <= yc < ay):
                    x = ax + (yc - ay) * (bx - ax) / (by - ay)
                    if x < lo:
                        lo = x
                    if x > hi:
                        hi = x
            if hi > lo:
                spans.append((lo, hi))
        if not spans:
            continue
        left_all = min(s[0] for s in spans)
        right_all = max(s[1] for s in spans)
        full_l = int(math.ceil(max(s[0] for s in spans))) if len(spans) == 4 else int(math.ceil(right_all))
        full_r = int(math.floor(min(s[1] for s in spans))) if len(spans) == 4 else full_l
        if full_r > full_l:
            cv.hline(max(cx0, full_l), min(cx1, full_r), row, colour)
        else:
            full_l = full_r = int(math.floor((left_all + right_all) / 2))
        for x in list(range(int(math.floor(left_all)), min(full_l, int(math.ceil(right_all)))) or []) + \
                list(range(max(full_r, int(math.floor(left_all))), int(math.ceil(right_all)) + 1)):
            if x < cx0 or x >= cx1:
                continue
            cover = 0.0
            for a, b in spans:
                cover += max(0.0, min(b, x + 1.0) - max(a, float(x)))
            cover /= 4.0
            if cover > 0.0:
                cv._blend(x, row, colour, min(1.0, cover))


class Live:
    def __init__(self, w, h, view="corner", order="bgrx"):
        self.w, self.h, self.order = w, h, order
        self.view = view if view in VIEWS else "corner"
        self.frame = Canvas(w, h, order)
        self.base = None
        self.base_key = None
        self.sprite = bytearray(w * h * 4)
        self.mask = bytearray(w * h * 4)
        self.box = None                 # the rows and columns the print covers: [top, bottom, left, right]
        self.drawn = -1                 # the last piece of the track drawn into the sprite
        self.want = -1                  # the piece the print should be drawn up to
        self.pos = None                 # where the head is drawn
        self.goal = None                # where the printer says it is
        self.at = None
        self.colours = [GREY] * 4
        self.active = 0
        self.track = None
        self._fed = None
        self._ready = False
        self.set_view(self.view)

    # -- the camera -------------------------------------------------------------------------------------------------
    def set_view(self, name):
        self.view = name if name in VIEWS else "corner"
        self.yaw, self.pitch = VIEWS[self.view]
        self.cy_, self.sy_ = math.cos(self.yaw), math.sin(self.yaw)
        self.cp, self.sp = math.cos(self.pitch), math.sin(self.pitch)
        self.viewer = twin._viewer(self.yaw, self.pitch)
        p = twin.PLATE
        x0, x1 = p["x"] - p["w"] / 2.0 - 22, p["x"] + p["w"] / 2.0 + 22
        y0, y1 = p["y"] - p["d"] / 2.0 - 8, twin.DOCK_Y + twin.HEAD["d"] / 2.0 + 14
        raw = [self._raw(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (NOZZLE_Z - FRAME_DOWN, twin.RAIL_Z + 8)]
        xs, ups = [r[0] for r in raw], [r[1] for r in raw]
        self.scale = min((self.w - 10) / (max(xs) - min(xs)), (self.h - 10) / (max(ups) - min(ups)))
        self.ox = self.w / 2.0 - (min(xs) + max(xs)) / 2.0 * self.scale
        self.oy = self.h / 2.0 + (min(ups) + max(ups)) / 2.0 * self.scale
        self.base_key = None
        self.clear_print()

    def _raw(self, x, y, z):
        X, Y, Z = x - twin.CENTRE[0], y - twin.CENTRE[1], z - twin.CENTRE[2]
        xr = X * self.cy_ - Y * self.sy_
        yr = X * self.sy_ + Y * self.cy_
        return xr, Z * self.cp + yr * self.sp, yr * self.cp - Z * self.sp

    def project(self, x, y, z):
        xr, up, depth = self._raw(x, y, z)
        return self.ox + xr * self.scale, self.oy - up * self.scale, depth

    # -- faces ------------------------------------------------------------------------------------------------------
    def _polys(self, faces):
        light = twin._norm(twin.LIGHT)
        out = []
        for pts, normal, colour in faces:
            if sum(normal[i] * self.viewer[i] for i in range(3)) <= 0:
                continue
            proj = [self.project(*p) for p in pts]
            lit = 0.55 + 0.45 * max(0.0, sum(normal[i] * light[i] for i in range(3)))
            out.append((sum(q[2] for q in proj) / len(proj), [(q[0], q[1]) for q in proj],
                        tuple(min(255, int(c * lit)) for c in colour)))
        out.sort(key=lambda d: -d[0])
        return out

    def _draw(self, cv, faces):
        for _depth, pts, shade in self._polys(faces):
            fill_poly_aa(cv, pts, shade)

    def _shell(self):
        """The machine cut open: the floor, the back and the side wall behind the bed. The front, the near wall and the lid
        are left out so the whole bed and the print on it can be seen."""
        b, W = twin.BODY, twin.WALL
        faces = []
        twin._box(faces, b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b["z0"] + W, twin.WHITE, inside=("+z",))
        twin._box(faces, b["x0"] + W, b["x1"] - W, b["y1"] - W, b["y1"], b["z0"] + W, b["z1"] - W, twin.WHITE,
                  inside=("-y",))
        if self.viewer[0] > 0:
            twin._box(faces, b["x0"], b["x0"] + W, b["y0"], b["y1"], b["z0"] + W, b["z1"] - W, twin.WHITE, inside=("+x",))
        else:
            twin._box(faces, b["x1"] - W, b["x1"], b["y0"], b["y1"], b["z0"] + W, b["z1"] - W, twin.WHITE, inside=("-x",))
        return faces

    def _static(self, plate_z):
        faces = self._shell()
        b, W = twin.BODY, twin.WALL
        for sx0, sx1 in ((b["x0"] + W, b["x0"] + W + 16), (b["x1"] - W - 16, b["x1"] - W)):          # the rails along Y
            twin._box(faces, sx0, sx1, b["y0"] + W, b["y1"] - W, twin.RAIL_Z, twin.RAIL_Z + 12, twin.RAIL)
        px0, py0 = twin.PLATE["x"] - twin.PLATE["w"] / 2.0, twin.PLATE["y"] - twin.PLATE["d"] / 2.0
        twin._box(faces, px0, px0 + twin.PLATE["w"], py0, py0 + twin.PLATE["d"], plate_z - 6, plate_z, twin.PEI)
        twin._box(faces, twin.PLATE["x"] - 20, twin.PLATE["x"] + 20, twin.PLATE["y"] + 60, twin.PLATE["y"] + 100,
                  b["z0"] + W, plate_z - 6, twin.RAIL)                                                    # the bed's column
        for i, dx in enumerate(twin.DOCK_XS):
            if i == self.active:
                continue
            twin._box(faces, dx - twin.HEAD["w"] / 2, dx + twin.HEAD["w"] / 2, twin.DOCK_Y - twin.HEAD["d"] / 2,
                      twin.DOCK_Y + twin.HEAD["d"] / 2, twin.RAIL_Z - 14 - twin.HEAD["h"], twin.RAIL_Z - 14, twin.HEADC)
            twin._box(faces, dx - 14, dx + 14, twin.DOCK_Y - twin.HEAD["d"] / 2 - 4, twin.DOCK_Y - twin.HEAD["d"] / 2,
                      twin.RAIL_Z - 14 - twin.HEAD["h"] + 50, twin.RAIL_Z - 14 - twin.HEAD["h"] + 80, self.colours[i % 4])
        return faces

    def _moving(self, hx, hy):
        faces = []
        b, W = twin.BODY, twin.WALL
        twin._box(faces, b["x0"] + W, b["x1"] - W, hy - 6, hy + 14, twin.RAIL_Z - 14, twin.RAIL_Z, twin.RAIL)   # the cross rail
        hw, hd = twin.HEAD["w"] / 2.0, twin.HEAD["d"] / 2.0
        twin._box(faces, hx - hw, hx + hw, hy - hd, hy + hd, HEAD_BOTTOM, twin.RAIL_Z - 14, twin.HEADC)
        twin._box(faces, hx - 3, hx + 3, hy - 3, hy + 3, NOZZLE_Z, HEAD_BOTTOM, twin.RAIL)
        twin._box(faces, hx - 14, hx + 14, hy - hd - 4, hy - hd, HEAD_BOTTOM + 50, HEAD_BOTTOM + 80,
                  self.colours[self.active % 4])
        return faces

    # -- the print --------------------------------------------------------------------------------------------------
    def clear_print(self):
        self.sprite = bytearray(self.w * self.h * 4)
        self.mask = bytearray(self.w * self.h * 4)
        self.box = None
        self.drawn = -1

    def _put(self, x, y, px):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 4
            self.sprite[i:i + 4] = px
            self.mask[i:i + 4] = b"\xff\xff\xff\xff"
            b = self.box
            if b is None:
                self.box = [y, y, x, x]
            else:
                if y < b[0]:
                    b[0] = y
                if y > b[1]:
                    b[1] = y
                if x < b[2]:
                    b[2] = x
                if x > b[3]:
                    b[3] = x

    def _piece(self, i):
        x0, y0, x1, y1, z, tool = self.track.piece(i)
        ax, ay, _d = self.project(x0, y0, NOZZLE_Z + z)
        bx, by, _d = self.project(x1, y1, NOZZLE_Z + z)
        col = self.colours[tool % 4]
        px = bytes((col[2], col[1], col[0], 255) if self.order == "bgrx" else (col[0], col[1], col[2], 255))
        x, y, ex, ey = int(round(ax)), int(round(ay)), int(round(bx)), int(round(by))
        dx, dy = abs(ex - x), -abs(ey - y)
        sx, sy = (1 if x < ex else -1), (1 if y < ey else -1)
        err = dx + dy
        for _ in range(dx - dy + 1):
            self._put(x, y, px)
            if x == ex and y == ey:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def grow(self, index, limit=CHUNK):
        """Draw the print up to piece `index`. A long stretch is drawn over several frames."""
        if index is None or not self.track:
            return
        if index < self.drawn - 40:                 # the print went back (a new layer view or a restart): start again
            self.clear_print()
        self.want = index
        stop = min(self.want, self.drawn + limit)
        for i in range(self.drawn + 1, stop + 1):
            self._piece(i)
        self.drawn = max(self.drawn, stop)

    # -- one frame --------------------------------------------------------------------------------------------------
    def feed(self, state, track, now):
        """Take the printer's latest reading: where the head is, which head, their colours, how far into the file."""
        ready = bool(track is not None and track.ready())
        if state is self._fed and track is self.track and ready == self._ready:
            return
        self._fed, self._ready = state, ready
        heads = state.get("heads") or []
        for h in heads:
            i = h.get("index", 0) % 4
            self.colours[i] = rgb(h["color"]) if h.get("color") else GREY
        active = next((h["index"] for h in heads if h.get("active")), self.active)
        if active != self.active:
            self.active, self.base_key = active, None
        self.track = track
        pos = state.get("pos")
        if pos:
            self.goal = (float(pos[0]), float(pos[1]), float(pos[2]))
            if self.pos is None:
                self.pos = self.goal
            if track is not None and track.ready():
                idx = track.nearest(state.get("file_position") or 0, self.goal)
                if idx is not None:
                    self.grow(idx)

    def render(self, now):
        """The picture for this moment (a Canvas the size of the view)."""
        if self.goal is not None:
            dt = 0.0 if self.at is None else max(0.0, min(now - self.at, 0.5))
            k = 1.0 - math.exp(-SPEED * dt)
            self.pos = tuple(p + (g - p) * k for p, g in zip(self.pos or self.goal, self.goal))
        self.at = now
        hx, hy, hz = self.pos if self.pos else (twin.PLATE["x"], twin.PLATE["y"], 0.0)
        plate_z = round((NOZZLE_Z - hz) * 2) / 2.0
        key = (plate_z, self.active, tuple(self.colours), self.w, self.h, self.view, self.order)
        if self.base is None or key != self.base_key:
            self.base = Canvas(self.w, self.h, self.order)
            self.base.fill(0, 0, self.w, self.h, self.background)
            self._draw(self.base, self._static(plate_z))
            self.base_key = key
        if self.want > self.drawn:
            self.grow(self.want)
        cv = self.frame
        cv.buf[:] = self.base.buf
        if self.box:
            self._lay_print(cv, hz)
        self._draw(cv, self._moving(hx, hy))
        return cv

    background = (14, 15, 17)

    def _lay_print(self, cv, z):
        """Copy the print over the picture, moved down by how far the bed has come down. A pixel is taken from the print
        where its mask is set, with one bitwise select a row."""
        top, bottom, left, right = self.box
        shift = int(round(z * self.cp * self.scale))
        a, b = left * 4, (right + 1) * 4
        for y in range(top, bottom + 1):
            yy = y + shift
            if yy < 0 or yy >= self.h:
                continue
            o = y * self.w * 4
            d = yy * self.w * 4
            m = int.from_bytes(self.mask[o + a:o + b], "little")
            if not m:
                continue
            f = int.from_bytes(cv.buf[d + a:d + b], "little")
            s = int.from_bytes(self.sprite[o + a:o + b], "little")
            cv.buf[d + a:d + b] = (f ^ ((f ^ s) & m)).to_bytes(b - a, "little")
