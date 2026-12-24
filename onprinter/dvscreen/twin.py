"""
A small 3D drawing of the U1 for the start-up screen, built from the same measurements as the 3D twin in the
Deja Vu1 app (frontend/twin3d-part1.js: the body, the door, the plate, the gantry rail and the four docked heads).
The app's twin needs WebGL, which the printer's screen does not have, so this one is drawn in plain Python: flat
shaded faces, back faces dropped, far faces drawn first. A frame is drawn once at twice the size and shrunk, so the
edges stay smooth, then kept, so turning the model costs almost nothing after the first pass.
"""

import math

from .canvas import Canvas

# Millimetres, as in the app's twin: x across, y front to back, z up.
BODY = {"x0": -93, "x1": 363, "y0": -95, "y1": 355, "z0": 8, "z1": 466}
DOOR = {"x0": -34, "x1": 304, "z0": 24, "z1": 356}
PLATE = {"w": 276, "d": 293, "x": 135, "y": 135.5}
DOCK_XS, DOCK_Y = (30, 100, 170, 240), 304
HEAD = {"w": 54, "d": 52, "h": 96}
RAIL_Z = 420
CENTRE = ((BODY["x0"] + BODY["x1"]) / 2.0, (BODY["y0"] + BODY["y1"]) / 2.0,
          (BODY["z0"] + BODY["z1"]) / 2.0)

WHITE, INSIDE, LID = (226, 228, 230), (62, 64, 70), (150, 153, 158)
PEI, HEADC, RAIL = (109, 90, 76), (24, 24, 27), (70, 73, 80)
WALL = 10
LIGHT = (-0.45, -0.75, 0.62)          # from the front left, above
_FRAMES = {}


def _norm(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def _box(faces, x0, x1, y0, y1, z0, z1, colour, inside=None, skip=()):
    """Six faces of a box. `inside` colours the faces that look into the chamber (`skip` names faces to leave out:
    -x, +x, -y, +y, -z, +z)."""
    p = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    quads = {"-x": (0, 4, 6, 2), "+x": (1, 3, 7, 5), "-y": (0, 1, 5, 4), "+y": (2, 6, 7, 3),
             "-z": (0, 2, 3, 1), "+z": (4, 5, 7, 6)}
    normals = {
        "-x": (-1, 0, 0), "+x": (1, 0, 0), "-y": (0, -1, 0), "+y": (0, 1, 0), "-z": (0, 0, -1),
        "+z": (0, 0, 1)
    }
    for key, idx in quads.items():
        if key in skip:
            continue
        col = colour
        if inside and key in inside:
            col = INSIDE
        faces.append(([p[i] for i in idx], normals[key], col))


def shell_faces():
    """The printer's body: floor, top frame, walls and the front around its open door. Nothing moves in it."""
    b, d = BODY, DOOR
    faces = []
    x0, x1, y0, y1, z0, z1 = b["x0"], b["x1"], b["y0"], b["y1"], b["z0"], b["z1"]
    _box(faces, x0, x1, y0, y1, z0, z0 + WALL, WHITE, inside=("+z",))                      # floor
    # The grey top frame; its smoked cover is left out so you can see down into the chamber.
    rims = (
        (x0, x1, y0, y0 + 28),
        (x0, x1, y1 - 28, y1),
        (x0, x0 + 28, y0, y1),
        (x1 - 28, x1, y0, y1),
    )
    for bx0, bx1, by0, by1 in rims:
        _box(faces, bx0, bx1, by0, by1, z1 - WALL, z1, LID, inside=("-z",))
    # left wall
    _box(faces, x0, x0 + WALL, y0, y1, z0 + WALL, z1 - WALL, WHITE, inside=("+x",))
    # right wall
    _box(faces, x1 - WALL, x1, y0, y1, z0 + WALL, z1 - WALL, WHITE, inside=("-x",))
    # back
    _box(faces, x0 + WALL, x1 - WALL, y1 - WALL, y1, z0 + WALL, z1 - WALL, WHITE, inside=("-y",))
    # The front, around the door: the door glass is left open so you see into the chamber.
    _box(faces, x0 + WALL, d["x0"], y0, y0 + WALL, z0 + WALL, z1 - WALL, WHITE, inside=("+y",))
    _box(faces, d["x1"], x1 - WALL, y0, y0 + WALL, z0 + WALL, z1 - WALL, WHITE, inside=("+y",))
    _box(faces, d["x0"], d["x1"], y0, y0 + WALL, d["z1"], z1 - WALL, WHITE, inside=("+y",))
    _box(faces, d["x0"], d["x1"], y0, y0 + WALL, z0 + WALL, d["z0"], WHITE, inside=("+y",))
    return faces


def model(heads=None, active=0, plate_z=170.0, made=0.0, head_x=135.0):
    """The faces of the printer. `heads` is a list of filament colours (four), `active` the head on the gantry,
    `made` how much of the little part on the plate is printed (0 to 1)."""
    faces = shell_faces()
    x0, x1 = BODY["x0"], BODY["x1"]
    # The plate.
    px0, py0 = PLATE["x"] - PLATE["w"] / 2.0, PLATE["y"] - PLATE["d"] / 2.0
    _box(faces, px0, px0 + PLATE["w"], py0, py0 + PLATE["d"], plate_z - 6, plate_z, PEI)
    # The rail across the top and the head riding on it.
    _box(faces, x0 + WALL, x1 - WALL, 120, 140, RAIL_Z - 14, RAIL_Z, RAIL)
    colours = list(heads or [(40, 90, 220), (235, 235, 235), (210, 40, 40), (60, 60, 60)])
    hx = head_x
    hb = RAIL_Z - 14 - HEAD["h"]
    _box(faces, hx - HEAD["w"] / 2, hx + HEAD["w"] / 2, 104, 104 + HEAD["d"], hb, RAIL_Z - 14,
         HEADC)
    # the nozzle
    _box(faces, hx - 3, hx + 3, 127, 133, hb - 12, hb, RAIL)
    _box(faces, hx - 14, hx + 14, 100, 104, hb + 50, hb + 80, colours[active % len(colours)])
    # The heads waiting in their docks at the back, each with its filament colour on top.
    for i, dx in enumerate(DOCK_XS):
        if i == active:
            continue
        _box(faces, dx - HEAD["w"] / 2, dx + HEAD["w"] / 2, DOCK_Y - HEAD["d"] / 2,
             DOCK_Y + HEAD["d"] / 2, RAIL_Z - 14 - HEAD["h"], RAIL_Z - 14, HEADC)
        _box(faces, dx - 14, dx + 14, DOCK_Y - HEAD["d"] / 2 - 4, DOCK_Y - HEAD["d"] / 2,
             RAIL_Z - 14 - HEAD["h"] + 50, RAIL_Z - 14 - HEAD["h"] + 80, colours[i % len(colours)])
    # A little part on the plate, as tall as the start-up has come.
    if made > 0.01:
        top = plate_z + 46 * made
        for i, col in enumerate(colours[:3]):
            cx = 85 + i * 50
            _box(faces, cx - 18, cx + 18, 112, 158, plate_z, top, col)
    return faces


def _project(p, yaw, pitch, scale, cx, cy):
    x, y, z = p[0] - CENTRE[0], p[1] - CENTRE[1], p[2] - CENTRE[2]
    cyw, syw = math.cos(yaw), math.sin(yaw)
    x, y = x * cyw - y * syw, x * syw + y * cyw
    cp, sp = math.cos(pitch), math.sin(pitch)
    # bigger is further from the viewer, who looks down from the front
    depth = y * cp - z * sp
    up = z * cp + y * sp
    persp = 1.0 / (1.0 + depth / 2600.0)
    return cx + x * scale * persp, cy - up * scale * persp, depth


def _viewer(yaw, pitch):
    cp, sp = math.cos(pitch), math.sin(pitch)
    # In view space the viewer looks along +depth, so towards the viewer is (0, -cp, sp) before turning back by yaw.
    vx, vy, vz = 0.0, -cp, sp
    c, s = math.cos(-yaw), math.sin(-yaw)
    return (vx * c - vy * s, vx * s + vy * c, vz)


def _fill_poly(cv, pts, colour):
    """Fill a convex polygon given as (x, y) points, one row at a time."""
    ys = [p[1] for p in pts]
    top, bottom = max(0, int(math.ceil(min(ys)))), min(cv.h - 1, int(math.floor(max(ys))))
    n = len(pts)
    for row in range(top, bottom + 1):
        yc = row + 0.5
        xs = []
        for i in range(n):
            (ax, ay), (bx, by) = pts[i], pts[(i + 1) % n]
            if (ay <= yc < by) or (by <= yc < ay):
                xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
        if len(xs) >= 2:
            left, right = int(round(min(xs))), int(round(max(xs)))
            if right > left:
                cv.hline(left, right, row, colour)


def render(w, h, yaw, pitch=0.58, background=(20, 21, 24), **kw):
    """One picture of the printer, w by h, turned by `yaw` radians, as an image (w, h, rgb bytes). `background` is
    one colour, or a (top, bottom) pair for a picture laid over a gradient."""
    ss = 2
    big = Canvas(w * ss, h * ss, "rgbx")
    if len(background) == 2 and isinstance(background[0], (tuple, list)):
        big.gradient(0, 0, big.w, big.h, tuple(background[0]), tuple(background[1]))
    else:
        big.fill(0, 0, big.w, big.h, tuple(background))
    scale = min(w, h) * ss / 800.0
    cx, cy = big.w / 2.0, big.h / 2.0 - 0.01 * big.h
    viewer = _viewer(yaw, pitch)
    light = _norm(LIGHT)
    drawn = []
    for pts, normal, colour in model(**kw):
        if sum(normal[i] * viewer[i] for i in range(3)) <= 0:
            continue                                   # facing away
        proj = [_project(p, yaw, pitch, scale, cx, cy) for p in pts]
        depth = sum(q[2] for q in proj) / len(proj)
        lit = 0.55 + 0.45 * max(0.0, sum(normal[i] * light[i] for i in range(3)))
        shade = tuple(min(255, int(c * lit)) for c in colour)
        drawn.append((depth, [(q[0], q[1]) for q in proj], shade))
    drawn.sort(key=lambda d: -d[0])                    # far first
    for _depth, pts, shade in drawn:
        _fill_poly(big, pts, shade)
    src = big.buf
    bw = big.w
    out = bytearray(w * h * 3)
    o = 0
    for y in range(h):
        r0, r1 = (2 * y) * bw * 4, (2 * y + 1) * bw * 4
        top, under = src[r0:r0 + bw * 4], src[r1:r1 + bw * 4]
        for ch in range(3):
            a, b = top[ch::8], top[ch + 4::8]
            c, d = under[ch::8], under[ch + 4::8]
            out[o + ch:o + w * 3:3] = bytes((a[i] + b[i] + c[i] + d[i]) >> 2 for i in range(w))
        o += w * 3
    return (w, h, bytes(out))


def frame(w, h, step, steps, background, made=0.0, heads=None):
    """A kept picture: the model turned to `step` of `steps` positions on a slow swing from left to right."""
    made_q = round(made * 8) / 8.0
    key = (w, h, step % steps, steps, repr(background), made_q,
           tuple(tuple(c) for c in heads or ()))
    got = _FRAMES.get(key)
    if got is None:
        if len(_FRAMES) > 80:
            _FRAMES.clear()
        turn = 2 * math.pi * (step % steps) / steps
        yaw = -0.62 + 0.42 * math.sin(turn)
        # the head glides across while the model swings
        head_x = 135.0 + 60.0 * math.sin(2 * turn)
        got = _FRAMES[key] = render(
            w, h, yaw, background=background, made=made_q, heads=heads, head_x=head_x
        )
    return got


def forget():
    """Drop the kept frames once the start-up is over, so they hold no memory while the screen runs."""
    _FRAMES.clear()


__all__ = ["render", "frame", "model", "forget"]
