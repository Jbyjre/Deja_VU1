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
import time

from . import twin
from .canvas import Canvas, font, rgb

# the nozzle tip's height above the floor; the bed comes up to it
NOZZLE_Z = 298.0
HEAD_BOTTOM = NOZZLE_Z + 12.0
VIEWS = {"corner": (-0.55, 0.92), "front": (0.0, 0.80), "side": (-1.15, 0.86), "top": (0.0, 1.5)}
# the machine cut open, the twin's own case, or the ink drawing
STYLES = ("open", "case", "drawing")
# how far below the nozzle the picture reaches (the bed goes down as the print grows)
FRAME_DOWN = 150.0
PITCH_MIN, PITCH_MAX = 0.25, 1.5      # how far a finger can tip it
COARSE_PIECES = 1200                  # pieces drawn (as longer strokes) in a frame while it turns
# quiet this long after a turn and the print is drawn in full again
SETTLE_S = 0.35
AUTO_RATE = 0.32                      # radians a second when Spin is on
PAPER, INK, INK_DIM, PHANTOM = (244, 242, 236), (34, 38, 46), (128, 132, 140), (96, 104, 120)
PAPER_PLATE = (236, 230, 218)
VIEW_ORDER = ("corner", "front", "side", "top")
# how quickly the drawn head catches up with a reading (1 / seconds)
SPEED = 14.0
# pieces of print drawn in one frame, so a long print builds up over a second or two
CHUNK = 3500
GREY = (150, 150, 156)


def fill_poly_aa(cv, pts, colour):
    """Fill a convex polygon with smooth edges: four sub-rows a pixel row, the covered share of the edge pixels blended."""
    ys = [p[1] for p in pts]
    top, bottom = (
        max(cv.clip[1], int(math.floor(min(ys)))),
        min(cv.clip[3] - 1, int(math.ceil(max(ys)))),
    )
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
        full_l = (int(math.ceil(max(
            s[0] for s in spans))) if len(spans) == 4 else int(math.ceil(right_all)))
        full_r = int(math.floor(min(s[1] for s in spans))) if len(spans) == 4 else full_l
        if full_r > full_l:
            cv.hline(max(cx0, full_l), min(cx1, full_r), row, colour)
        else:
            full_l = full_r = int(math.floor((left_all + right_all) / 2))
        for x in list(
            range(int(math.floor(left_all)), min(full_l, int(math.ceil(right_all)))) or []
        ) + list(range(max(full_r, int(math.floor(left_all))), int(math.ceil(right_all)) + 1)):
            if x < cx0 or x >= cx1:
                continue
            cover = 0.0
            for a, b in spans:
                cover += max(0.0, min(b, x + 1.0) - max(a, float(x)))
            cover /= 4.0
            if cover > 0.0:
                cv._blend(x, row, colour, min(1.0, cover))


def ink_line(cv, x0, y0, x1, y1, col, dash=None):
    """A one-pixel line with smooth edges (Wu's method), optionally dashed: `dash` is on, off, on, off... in pixels."""
    dx, dy = x1 - x0, y1 - y0
    if abs(dx) + abs(dy) < 0.5:
        return
    steep = abs(dy) > abs(dx)
    if steep:
        x0, y0, x1, y1, dx, dy = y0, x0, y1, x1, dy, dx
    if x0 > x1:
        x0, y0, x1, y1 = x1, y1, x0, y0
        dx, dy = -dx, -dy
    grad = dy / dx if dx else 0.0
    along = math.sqrt(1.0 + grad * grad)
    total = float(sum(dash)) if dash else 0.0
    for x in range(int(round(x0)), int(round(x1)) + 1):
        if dash:
            p = ((x - x0) * along) % total
            on = True
            for length in dash:
                if p < length:
                    break
                p -= length
                on = not on
            if not on:
                continue
        y = y0 + grad * (x - x0)
        yi = int(math.floor(y))
        f = y - yi
        if steep:
            cv._blend(yi, x, col, 1.0 - f)
            cv._blend(yi + 1, x, col, f)
        else:
            cv._blend(x, yi, col, 1.0 - f)
            cv._blend(x, yi + 1, col, f)


class Live:
    def __init__(self, w, h, view="corner", order="bgrx", style="open"):
        self.w, self.h, self.order = w, h, order
        self.style = style if style in STYLES else "open"
        self.frame = Canvas(w, h, order)
        self.base = None
        self.base_key = None
        self.sprite = bytearray(w * h * 4)
        self.mask = bytearray(w * h * 4)
        # the rows and columns the print covers: [top, bottom, left, right]
        self.box = None
        self.drawn = -1                 # the last piece of the track drawn into the sprite
        self.want = -1                  # the piece the print should be drawn up to
        # a piece chosen on the layer slider: the print stops there (None follows the head)
        self.cut = None
        self.pos = None                 # where the head is drawn
        self.goal = None                # where the printer says it is
        self.at = None
        self.colours = [GREY] * 4
        self.active = 0
        self.track = None
        self.layer = (None, None)
        self._fed = None
        self._ready = False
        # turning: the print is drawn as longer strokes until the picture is still again
        self.coarse = False
        self.moved_at = None
        # seconds a picture takes, smoothed, so a slow printer draws a coarser print
        self.cost = 0.02
        self.cam_key = None
        self.view = view if view in VIEWS else "corner"
        self.look(self.view)

    # -- the camera -------------------------------------------------------------------------------------------------
    def look(self, view, dyaw=0.0, dpitch=0.0):
        """Point the camera: a preset angle (corner, front, side or top), turned by (dyaw, dpitch) radians."""
        view = view if view in VIEWS else "corner"
        key = (view, round(dyaw, 4), round(dpitch, 4))
        if key == self.cam_key:
            return
        self.cam_key, self.view = key, view
        yaw, pitch = VIEWS[view]
        self.set_camera(yaw + dyaw, pitch + dpitch, preset=not (dyaw or dpitch))

    def set_view(self, name):
        self.look(name)

    def set_camera(self, yaw, pitch, preset=False):
        self.yaw, self.pitch = yaw, max(PITCH_MIN, min(PITCH_MAX, pitch))
        self.cy_, self.sy_ = math.cos(self.yaw), math.sin(self.yaw)
        self.cp, self.sp = math.cos(self.pitch), math.sin(self.pitch)
        self.viewer = twin._viewer(self.yaw, self.pitch)
        self._fit()
        self.base_key = None
        self.clear_print()
        if not preset:
            self.coarse, self.moved_at = True, None

    def set_style(self, name):
        name = name if name in STYLES else "open"
        if name != self.style:
            self.style = name
            self._fit()
            self.base_key = None
            self.clear_print()

    def _frame(self):
        """The box the picture is fitted to: the whole case for the twin's own case, else the bed and what moves over it."""
        if self.style == "case":
            b = twin.BODY
            return b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b["z1"]
        p = twin.PLATE
        return (p["x"] - p["w"] / 2.0 - 22, p["x"] + p["w"] / 2.0 + 22, p["y"] - p["d"] / 2.0 - 8,
                twin.DOCK_Y + twin.HEAD["d"] / 2.0 + 14, NOZZLE_Z - FRAME_DOWN, twin.RAIL_Z + 8)

    def _fit(self):
        """Scale so the box fits at every turn of the machine (a turning picture keeps one size), centred on the box."""
        x0, x1, y0, y1, z0, z1 = self._frame()
        centre = ((x0 + x1) / 2.0, (y0 + y1) / 2.0, (z0 + z1) / 2.0)
        best = 1e9
        for k in range(12):
            ca, sa = math.cos(k * math.pi / 6.0), math.sin(k * math.pi / 6.0)
            across = height = 1.0
            for x in (x0, x1):
                for y in (y0, y1):
                    X, Y = x - centre[0], y - centre[1]
                    xr, yr = X * ca - Y * sa, X * sa + Y * ca
                    for z in (z0, z1):
                        across = max(across, abs(xr))
                        height = max(height, abs((z - centre[2]) * self.cp + yr * self.sp))
            best = min(best, (self.w - 10) / 2.0 / across, (self.h - 10) / 2.0 / height)
        self.scale = best
        xr, up, _depth = self._raw(*centre)
        self.ox = self.w / 2.0 - xr * self.scale
        self.oy = self.h / 2.0 + up * self.scale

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
                        tuple(min(255, int(c * lit)) for c in colour), colour, lit))
        out.sort(key=lambda d: -d[0])
        return out

    def _paper(self, colour, lit):
        """A face in the ink drawing: paper a shade darker where the light is less. A filament marker keeps its colour."""
        if colour in self.colours:
            return tuple(min(255, int(c * lit)) for c in colour)
        k = 0.90 + 0.10 * (lit - 0.55) / 0.45
        base = PAPER_PLATE if colour == twin.PEI else PAPER
        return tuple(int(c * k) for c in base)

    def _draw(self, cv, faces):
        drawing = self.style == "drawing"
        for _depth, pts, shade, colour, lit in self._polys(faces):
            if not drawing:
                fill_poly_aa(cv, pts, shade)
                continue
            fill_poly_aa(cv, pts, self._paper(colour, lit))
            ink = INK_DIM if colour in (twin.WHITE, twin.INSIDE, twin.LID) else INK
            for i in range(len(pts)):
                a, b = pts[i], pts[(i + 1) % len(pts)]
                ink_line(cv, a[0], a[1], b[0], b[1], ink)

    def _shell(self):
        """The machine cut open: the floor, the back and the side wall behind the bed. The front, the near wall and the lid
        are left out so the whole bed and the print on it can be seen."""
        b, W = twin.BODY, twin.WALL
        faces = []
        twin._box(faces,
                  b["x0"],
                  b["x1"],
                  b["y0"],
                  b["y1"],
                  b["z0"],
                  b["z0"] + W,
                  twin.WHITE,
                  inside=("+z", ))
        twin._box(faces,
                  b["x0"] + W,
                  b["x1"] - W,
                  b["y1"] - W,
                  b["y1"],
                  b["z0"] + W,
                  b["z1"] - W,
                  twin.WHITE,
                  inside=("-y", ))
        if self.viewer[0] > 0:
            twin._box(faces,
                      b["x0"],
                      b["x0"] + W,
                      b["y0"],
                      b["y1"],
                      b["z0"] + W,
                      b["z1"] - W,
                      twin.WHITE,
                      inside=("+x", ))
        else:
            twin._box(faces,
                      b["x1"] - W,
                      b["x1"],
                      b["y0"],
                      b["y1"],
                      b["z0"] + W,
                      b["z1"] - W,
                      twin.WHITE,
                      inside=("-x", ))
        return faces

    def _static(self, plate_z):
        faces = twin.shell_faces() if self.style == "case" else self._shell()
        b, W = twin.BODY, twin.WALL
        # the rails along Y
        for sx0, sx1 in ((b["x0"] + W, b["x0"] + W + 16), (b["x1"] - W - 16, b["x1"] - W)):
            twin._box(faces, sx0, sx1, b["y0"] + W, b["y1"] - W, twin.RAIL_Z, twin.RAIL_Z + 12,
                      twin.RAIL)
        px0, py0 = twin.PLATE["x"] - twin.PLATE["w"] / 2.0, twin.PLATE["y"] - twin.PLATE["d"] / 2.0
        twin._box(faces, px0, px0 + twin.PLATE["w"], py0, py0 + twin.PLATE["d"], plate_z - 6,
                  plate_z, twin.PEI)
        twin._box(faces, twin.PLATE["x"] - 20, twin.PLATE["x"] + 20, twin.PLATE["y"] + 60,
                  twin.PLATE["y"] + 100,
                  # the bed's column
                  b["z0"] + W, plate_z - 6, twin.RAIL)
        for i, dx in enumerate(twin.DOCK_XS):
            if i == self.active:
                continue
            twin._box(faces, dx - twin.HEAD["w"] / 2, dx + twin.HEAD["w"] / 2,
                      twin.DOCK_Y - twin.HEAD["d"] / 2, twin.DOCK_Y + twin.HEAD["d"] / 2,
                      twin.RAIL_Z - 14 - twin.HEAD["h"], twin.RAIL_Z - 14, twin.HEADC)
            twin._box(faces, dx - 14, dx + 14, twin.DOCK_Y - twin.HEAD["d"] / 2 - 4,
                      twin.DOCK_Y - twin.HEAD["d"] / 2, twin.RAIL_Z - 14 - twin.HEAD["h"] + 50,
                      twin.RAIL_Z - 14 - twin.HEAD["h"] + 80, self.colours[i % 4])
        return faces

    def _moving(self, hx, hy):
        faces = []
        b, W = twin.BODY, twin.WALL
        # the cross rail
        twin._box(faces, b["x0"] + W, b["x1"] - W, hy - 6, hy + 14, twin.RAIL_Z - 14, twin.RAIL_Z,
                  twin.RAIL)
        hw, hd = twin.HEAD["w"] / 2.0, twin.HEAD["d"] / 2.0
        twin._box(faces, hx - hw, hx + hw, hy - hd, hy + hd, HEAD_BOTTOM, twin.RAIL_Z - 14,
                  twin.HEADC)
        twin._box(faces, hx - 3, hx + 3, hy - 3, hy + 3, NOZZLE_Z, HEAD_BOTTOM, twin.RAIL)
        twin._box(faces, hx - 14, hx + 14, hy - hd - 4, hy - hd, HEAD_BOTTOM + 50, HEAD_BOTTOM + 80,
                  self.colours[self.active % 4])
        return faces

    # -- the drawing's sheet: what the app's engineering drawing adds to the lines -------------------------------------
    def _line3(self, cv, a, b, col, dash=None):
        p, q = self.project(*a), self.project(*b)
        ink_line(cv, p[0], p[1], q[0], q[1], col, dash)

    def _sheet_static(self, cv, plate_z):
        """The border, the 270 mm build volume as a dash-dot line and the plate's centre lines."""
        w, h = self.w, self.h
        for x, y, ww, hh in ((3, 3, w - 6, 1), (3, h - 4, w - 6, 1), (3, 3, 1, h - 6), (w - 4, 3, 1,
                                                                                        h - 6)):
            cv.fill(x, y, ww, hh, INK)
        top, low = NOZZLE_Z, NOZZLE_Z - 270.0
        c = ((0, 0), (270, 0), (270, 270), (0, 270))
        for i in range(4):
            (ax, ay), (bx, by) = c[i], c[(i + 1) % 4]
            self._line3(cv, (ax, ay, low), (bx, by, low), PHANTOM, (9, 3, 2, 3))
            self._line3(cv, (ax, ay, top), (bx, by, top), PHANTOM, (9, 3, 2, 3))
            self._line3(cv, (ax, ay, low), (ax, ay, top), PHANTOM, (9, 3, 2, 3))
        self._line3(cv, (135, -12, plate_z), (135, 282, plate_z), INK_DIM, (12, 3, 2, 3))
        self._line3(cv, (-12, 135, plate_z), (282, 135, plate_z), INK_DIM, (12, 3, 2, 3))

    def _arrow(self, cv, tip, toward):
        dx, dy = toward[0] - tip[0], toward[1] - tip[1]
        n = math.hypot(dx, dy) or 1.0
        dx, dy = dx / n, dy / n
        bx, by = tip[0] + dx * 7, tip[1] + dy * 7
        fill_poly_aa(cv, [tip, (bx - dy * 2.6, by + dx * 2.6), (bx + dy * 2.6, by - dx * 2.6)], INK)

    def _dim(self, cv, a, b, off, label):
        """A dimension: extension lines, a line with arrows and its figure, the way the app's drawing writes one."""
        pa, pb = self.project(*a)[:2], self.project(*b)[:2]
        da = self.project(a[0] + off[0], a[1] + off[1], a[2] + off[2])[:2]
        db = self.project(b[0] + off[0], b[1] + off[1], b[2] + off[2])[:2]
        ink_line(cv, pa[0], pa[1], da[0], da[1], INK_DIM)
        ink_line(cv, pb[0], pb[1], db[0], db[1], INK_DIM)
        ink_line(cv, da[0], da[1], db[0], db[1], INK)
        self._arrow(cv, da, db)
        self._arrow(cv, db, da)
        mx, my = (da[0] + db[0]) / 2.0, (da[1] + db[1]) / 2.0
        horizontal = abs(db[0] - da[0]) > abs(db[1] - da[1])
        width = font("small").width(label)
        cv.text(mx - width / 2.0 if horizontal else mx + 6,
                my - font("small").line - 1 if horizontal else my - 6, label, INK, "small", PAPER)

    def _sheet(self, cv, hx, hy, hz, plate_z):
        """The parts of the sheet that follow the printer: the nozzle's place on the plate, the dimensions, a balloon on
        each head with its colour, and the title block."""
        px, py, _d = self.project(hx, hy, plate_z)
        cv.ring_outline(px, py, 4, INK, 1)
        ink_line(cv, px - 8, py, px + 8, py, INK)
        ink_line(cv, px, py - 8, px, py + 8, INK)
        if self.view == "top":
            self._dim(cv, (0, -8, NOZZLE_Z), (hx, -8, NOZZLE_Z), (0, -40, 0), "X %.1f" % hx)
            self._dim(cv, (0, 0, NOZZLE_Z), (0, hy, NOZZLE_Z), (-46, 0, 0), "Y %.1f" % hy)
        else:
            self._dim(cv, (-8, 0, plate_z), (-8, 0, NOZZLE_Z), (-40, 0, 0), "Z %.1f" % hz)
            if self.view == "front":
                self._dim(cv, (0, 0, plate_z), (hx, 0, plate_z), (0, 0, -34), "X %.1f" % hx)
        small = font("small")
        for i in range(4):
            x, y = (hx, hy) if i == self.active else (twin.DOCK_XS[i], twin.DOCK_Y)
            bx, by, _d = self.project(x, y, twin.RAIL_Z - 14)
            cy = by - 17
            ink_line(cv, bx, by, bx, cy + 8, INK)
            cv.ring_outline(bx, cy, 8, INK, 1)
            cv.text_center(bx, cy - small.line // 2, str(i + 1), INK, "small", PAPER)
            cv.fill(int(bx) + 11, int(cy) - 3, 6, 6, self.colours[i])
        bw = min(self.w - 16, 150)
        rh = small.line + 4
        bx, by = self.w - 8 - bw, self.h - 8 - rh * 2
        cv.fill(bx, by, bw + 1, rh * 2 + 1, PAPER)
        for y in (by, by + rh, by + 2 * rh):
            cv.fill(bx, y, bw + 1, 1, INK)
        for x in (bx, bx + bw):
            cv.fill(x, by, 1, rh * 2 + 1, INK)
        cut = min(56, bw // 2)
        cv.fill(bx + cut, by + rh, 1, rh, INK)
        cv.text(bx + 4, by + 2, "U1 drawing, live", INK, "small", PAPER, maxw=bw - 8)
        layer, total = self.layer
        names = {"corner": "Corner", "front": "Front", "side": "Side", "top": "Top"}
        cv.text(
            bx + 4, by + rh + 2, names.get(self.view, "Turned"), INK, "small", PAPER, maxw=cut - 6
        )
        cv.text(bx + cut + 4,
                by + rh + 2, ("Layer %s/%s" % (layer, total)) if layer and total else "mm",
                INK,
                "small",
                PAPER,
                maxw=bw - cut - 8)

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

    def _stroke(self, x0, y0, x1, y1, z, tool):
        ax, ay, _d = self.project(x0, y0, NOZZLE_Z + z)
        bx, by, _d = self.project(x1, y1, NOZZLE_Z + z)
        col = self.colours[tool % 4]
        px = bytes(
            (col[2], col[1], col[0], 255) if self.order == "bgrx" else (col[0], col[1], col[2], 255)
        )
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

    def _piece(self, i):
        x0, y0, x1, y1, z, tool = self.track.piece(i)
        self._stroke(x0, y0, x1, y1, z, tool)

    def _chord(self, i, j):
        """Pieces i to j as one stroke when they lie on one layer in one colour; else the first and the last."""
        a, b = self.track.piece(i), self.track.piece(j)
        if abs(a[4] - b[4]) < 0.05 and a[5] == b[5]:
            self._stroke(a[0], a[1], b[2], b[3], a[4], a[5])
        else:
            self._piece(i)
            self._piece(j)

    def grow(self, index, limit=CHUNK):
        """Draw the print up to piece `index`. A long stretch is drawn over several frames; while the machine turns the
        whole stretch is drawn at once as longer strokes, and in full again when the picture has been still a moment."""
        if index is None or not self.track:
            return
        # the print went back (a new layer view or a restart): start again
        if index < self.drawn - 40:
            self.clear_print()
        self.want = index
        if self.coarse:
            start = self.drawn + 1
            if index < start:
                return
            share = max(300, min(3000, int(COARSE_PIECES * 0.05 / max(self.cost, 0.01))))
            stride = max(1, -(-(index - start + 1) // share))
            i = start
            while i <= index:
                j = min(i + stride - 1, index)
                self._chord(i, j) if j > i else self._piece(i)
                i = j + 1
            self.drawn = index
            return
        stop = min(self.want, self.drawn + limit)
        for i in range(self.drawn + 1, stop + 1):
            self._piece(i)
        self.drawn = max(self.drawn, stop)

    def set_cut(self, index):
        """Show the print only up to this piece (an earlier layer, chosen on the slider); None goes back to following the
        head. Going back to a lower piece starts the drawing again so nothing above the cut stays."""
        if index == self.cut:
            return
        if index is not None and index < self.drawn:
            self.clear_print()
        self.cut = index
        # the next reading is taken again, so the picture changes at once
        self._fed = None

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
        self.layer = (state.get("layer"), state.get("layers"))
        pos = state.get("pos")
        if pos:
            self.goal = (float(pos[0]), float(pos[1]), float(pos[2]))
            if self.pos is None:
                self.pos = self.goal
        if track is not None and track.ready():
            if self.cut is not None:
                self.grow(min(self.cut, track.count() - 1))
            elif pos:
                idx = track.nearest(state.get("file_position") or 0, self.goal)
                if idx is not None:
                    self.grow(idx)

    @property
    def background(self):
        return PAPER if self.style == "drawing" else (14, 15, 17)

    def render(self, now):
        """The picture for this moment (a Canvas the size of the view)."""
        started = time.perf_counter()
        if self.goal is not None:
            dt = 0.0 if self.at is None else max(0.0, min(now - self.at, 0.5))
            k = 1.0 - math.exp(-SPEED * dt)
            self.pos = tuple(p + (g - p) * k for p, g in zip(self.pos or self.goal, self.goal))
        self.at = now
        if self.coarse:
            if self.moved_at is None:
                self.moved_at = now
            elif now - self.moved_at > SETTLE_S:
                self.coarse = False
                self.clear_print()
        hx, hy, hz = self.pos if self.pos else (twin.PLATE["x"], twin.PLATE["y"], 0.0)
        plate_z = round((NOZZLE_Z - hz) * 2) / 2.0
        key = (plate_z, self.active, tuple(self.colours), self.w, self.h, self.cam_key, self.order,
               self.style)
        if self.base is None or key != self.base_key:
            self.base = Canvas(self.w, self.h, self.order)
            self.base.fill(0, 0, self.w, self.h, self.background)
            self._draw(self.base, self._static(plate_z))
            if self.style == "drawing":
                self._sheet_static(self.base, plate_z)
            self.base_key = key
        if self.want > self.drawn:
            self.grow(self.want)
        cv = self.frame
        cv.buf[:] = self.base.buf
        if self.box:
            self._lay_print(cv, hz)
        self._draw(cv, self._moving(hx, hy))
        if self.style == "drawing":
            self._sheet(cv, hx, hy, hz, plate_z)
        self.cost = 0.8 * self.cost + 0.2 * (time.perf_counter() - started)
        return cv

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
