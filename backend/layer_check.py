"""
The first-layer check: where the file's first layer puts plastic, does the printer's camera see it there, in
the colour the file asks for? Pure functions: no printer, no files, no clock.

`read_first_layer` reads which square millimetres each head covers on the first layer. Four points the person
picked in the camera picture tie the bed's millimetres to the picture (`homography`). `judge` then samples the
picture where each head's plastic should be and where bare plate should be, and says per head: it is there, it
is missing, it is patchy, its colour is wrong, two heads look swapped, or the camera cannot tell. Lighting and
the camera's white balance move colours a lot, so only gross colour differences count, and a part that looks
like the plate (black on a dark plate) is "cannot tell", never a guess.
"""

import itertools
import math
import struct

import gcode_tools

BED = 270.0                     # the U1's print area in millimetres
GRID = 270                      # one cell per square millimetre
DEFAULT_WIDTH = 0.45
# a first layer is tens of thousands of lines; this only stops a hostile file
MAX_LINES = 3_000_000
# per head: enough for a steady median, cheap enough for a small computer
MAX_SAMPLES = 900
# this share of a head's spots must differ from the plate to say "it is there"
COVERED = 0.8
NOTHING = 0.25                  # under this share, nothing is there
# CIEDE2000 a spot must differ from the plate (raised for a noisy plate)
MIN_DIFFERENCE = 9.0
# "nothing there" means something only for a colour that would differ this much in any light
MUST_SHOW = 16.0
EXPOSURES = (0.45, 0.7, 1.0, 1.35)
# brightness change between pictures that says something moved over the spot
UNSTABLE = 36
# a spot this close to the nozzle is behind the print head: the picture says nothing of it
HEAD_HIDES_MM = 45.0
ORDER = ("square", "circle", "triangle", "ring")
# Lines the camera should not be asked about: the purge lines and tower mix colours, supports and sparse infill
# are printed with gaps on purpose, and a skirt is one thin line.
_NOT_SAMPLED = ("custom", "skirt", "prime tower", "prime-tower", "wipe tower", "support",
                "sparse infill", "fill")
BAD = ("missing", "patchy", "colour", "swapped")


# ---------------------------------------------------------------------------
# The file's first layer
# ---------------------------------------------------------------------------

def read_first_layer(lines):
    """
    What the first layer covers. `lines` is any iterable of text lines; reading stops where the second layer
    begins, so a printer's file can be read as it arrives. Returns {"tools", "cells" (tool: spots the camera
    can judge), "paint" (every printed spot: tool), "parts" ((tool, object): spots)} or {"reason"}.
    """
    x = y = e = 0.0
    absolute = absolute_e = True
    tool, obj, feature, width = 0, None, "", DEFAULT_WIDTH
    layer = 0
    cells, paint, parts = {}, {}, {}
    for count, raw in enumerate(lines):
        if count >= MAX_LINES:
            break
        text = raw.strip()
        if not text:
            continue
        if text[0] == ";":
            note = text[1:].strip()
            upper = note[:16].upper()
            if upper.startswith("LAYER_CHANGE"):
                layer += 1
                if layer > 1:
                    break
            elif upper.startswith("LAYER:") and upper[6:].strip().isdigit():
                layer = 1 if int(upper[6:].strip()) == 0 else layer + 1
                if layer > 1:
                    break
            elif upper.startswith("TYPE:") or upper.startswith("FEATURE:"):
                feature = note.split(":", 1)[1].strip().lower()
            elif upper.startswith("WIDTH:"):
                value = gcode_tools._num(note.split(":", 1)[1])
                width = value if value and 0 < value < 3 else width
            elif note.startswith("printing object "):
                obj = note[16:].split(" id:")[0][:80]
            elif note.startswith("stop printing object "):
                obj = None
            continue
        cmd, params, _ = gcode_tools.klipper_command(raw)
        if cmd in ("G0", "G1", "G2", "G3"):
            nx, ny = gcode_tools._num(params.get("X")), gcode_tools._num(params.get("Y"))
            nx = x if nx is None else (nx if absolute else x + nx)
            ny = y if ny is None else (ny if absolute else y + ny)
            extruded = 0.0
            ev = gcode_tools._num(params.get("E"))
            if ev is not None:
                if absolute and absolute_e:
                    extruded, e = ev - e, ev
                else:
                    extruded, e = ev, e + ev
            if layer == 1 and extruded > 0 and (nx != x or ny != y):
                points = [(nx, ny)]
                if cmd in ("G2", "G3"):
                    i, j = gcode_tools._num(params.get("I")) or 0.0, gcode_tools._num(
                        params.get("J")) or 0.0
                    if i or j:
                        arc = gcode_tools._arc_points({"X": x, "Y": y, "Z": 0.0},
                                                      {"X": nx, "Y": ny, "Z": 0.0}, i, j,
                                                      cmd == "G2")
                        points = [(px, py) for px, py, _z in arc]
                spots = []
                px, py = x, y
                for qx, qy in points:
                    _walk(px, py, qx, qy, spots)
                    px, py = qx, qy
                for spot in spots:
                    paint[spot] = tool
                if not any(feature.startswith(skip) for skip in _NOT_SAMPLED):
                    cells.setdefault(tool, set()).update(spots)
                    parts.setdefault((tool, obj), set()).update(spots)
            x, y = nx, ny
        elif cmd == "G90":
            absolute = True
        elif cmd == "G91":
            absolute = False
        elif cmd == "M82":
            absolute_e = True
        elif cmd == "M83":
            absolute_e = False
        elif cmd == "G92":
            value = gcode_tools._num(params.get("E"))
            if value is not None:
                e = value
        elif cmd.startswith("T") and cmd[1:].isdigit():
            if int(cmd[1:]) < 4:
                tool = int(cmd[1:])
        elif cmd == "EXCLUDE_OBJECT_START":
            obj = gcode_tools._extended(text.split(";", 1)[0]).get("NAME", "")[:80] or None
        elif cmd == "EXCLUDE_OBJECT_END":
            obj = None
    if not layer:
        return {
            "reason": "This file does not mark where each layer starts, so its first layer cannot "
                      "be told apart"
        }
    if not cells:
        return {
            "reason": "Nothing on this file's first layer is wide enough for the camera to judge"
        }
    return {"tools": sorted(cells), "cells": cells, "paint": paint, "parts": parts}


def _walk(x0, y0, x1, y1, out):
    """The square-millimetre cells a straight line passes through, inside the bed."""
    steps = max(1, int(math.ceil(math.hypot(x1 - x0, y1 - y0) / 0.4)))
    if steps > 2000:
        steps = 2000
    dx, dy = (x1 - x0) / steps, (y1 - y0) / steps
    for k in range(steps + 1):
        px, py = x0 + dx * k, y0 + dy * k
        if 0 <= px < BED and 0 <= py < BED:
            out.append((int(px), int(py)))


def interior(spots):
    """The spots with plastic all round them: the camera reads these without seeing the plate at an edge."""
    return {(i, j) for i, j in spots
            if all((i + a, j + b) in spots for a in (-1, 0, 1) for b in (-1, 0, 1))}


def _grown(spots, reach):
    """Every row of the bed as a bit mask of the cells within `reach` of any of `spots`."""
    rows = [0] * GRID
    for i, j in spots:
        rows[j] |= 1 << i
    wide = []
    for row in rows:
        out = row
        for k in range(1, reach + 1):
            out |= (row << k) | (row >> k)
        wide.append(out)
    grown = []
    for j in range(GRID):
        out = 0
        for k in range(max(0, j - reach), min(GRID, j + reach + 1)):
            out |= wide[k]
        grown.append(out)
    return grown


# ---------------------------------------------------------------------------
# Tying the bed to the picture
# ---------------------------------------------------------------------------

def _area(points):
    return sum(points[k][0] * points[(k + 1) % 4][1] - points[(k + 1) % 4][0] * points[k][1]
               for k in range(4)) / 2


def _convex(points):
    turns = []
    for k in range(4):
        (ax, ay), (bx, by), (cx, cy) = points[k], points[(k + 1) % 4], points[(k + 2) % 4]
        turns.append((bx - ax) * (cy - by) - (by - ay) * (cx - bx))
    return all(t > 0 for t in turns) or all(t < 0 for t in turns)


def corner_problem(bed_points, picture_points):
    """Why these four picked points cannot tie the bed to the picture, in words; None when they can."""
    if len(picture_points) != 4 or len(bed_points) != 4:
        return "Pick all four shapes"
    for u, v in picture_points:
        if not (0 <= u <= 1 and 0 <= v <= 1):
            return "A picked point is outside the picture"
    for a, b in itertools.combinations(picture_points, 2):
        if math.dist(a, b) < 0.03:
            return "Two picked points are on top of each other: pick each shape once"
    if not _convex(picture_points) or abs(_area(picture_points)) < 0.02:
        return (
            "Those points do not make the outline of the four shapes: pick them in the order asked"
        )
    # Picture y grows downward and bed y grows toward the back, so a camera above the bed turns the order round.
    if (_area(picture_points) > 0) == (_area(bed_points) > 0):
        return "Those points are mirrored: pick the shapes in the order asked"
    return None


def homography(bed_points, picture_points):
    """The 3 x 3 map from bed millimetres to picture fractions (0 to 1) through four points; ValueError in words."""
    problem = corner_problem(bed_points, picture_points)
    if problem:
        raise ValueError(problem)
    rows = []
    for (bx, by), (u, v) in zip(bed_points, picture_points):
        x, y = bx / BED, by / BED
        rows.append([x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y, u])
        rows.append([0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y, v])
    return _solve(rows) + [1.0]


def _solve(rows):
    n = len(rows)
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(rows[r][col]))
        if abs(rows[pivot][col]) < 1e-10:
            raise ValueError(
                "Those points do not make the outline of the four shapes: pick them in the order "
                "asked"
            )
        rows[col], rows[pivot] = rows[pivot], rows[col]
        for r in range(n):
            if r != col and rows[r][col]:
                factor = rows[r][col] / rows[col][col]
                rows[r] = [a - factor * b for a, b in zip(rows[r], rows[col])]
    return [rows[r][n] / rows[r][r] for r in range(n)]


def project(h, bx, by):
    """Where a point of the bed appears, as picture fractions; None when it is behind the camera."""
    x, y = bx / BED, by / BED
    w = h[6] * x + h[7] * y + h[8]
    if w <= 1e-9:
        return None
    return (h[0] * x + h[1] * y + h[2]) / w, (h[3] * x + h[4] * y + h[5]) / w


# ---------------------------------------------------------------------------
# Colour
# ---------------------------------------------------------------------------

def parse_hex(text):
    value = str(text or "").strip().lstrip("#")
    if len(value) not in (6, 8):
        return None
    try:
        return tuple(int(value[k:k + 2], 16) for k in (0, 2, 4))
    except ValueError:
        return None


def to_hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def _linear(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


_LINEAR = [_linear(c) for c in range(256)]


def lab(rgb):
    """CIE L*a*b* (D65) of an sRGB colour."""
    r, g, b = (_LINEAR[int(c)] for c in rgb)
    xr = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    yr = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    zr = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883
    fx, fy, fz = (t**(1 / 3) if t > 216 / 24389 else (841 / 108) * t + 4 / 29 for t in (xr, yr, zr))
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def de2000(first, second, light_weight=1.0):
    """CIEDE2000 between two L*a*b* colours; `light_weight` above 1 makes brightness count for less."""
    l1, a1, b1 = first
    l2, a2, b2 = second
    mean_c = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    g = 0.5 * (1 - math.sqrt(mean_c ** 7 / (mean_c ** 7 + 25.0 ** 7)))
    a1p, a2p = (1 + g) * a1, (1 + g) * a2
    c1, c2 = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1 = math.degrees(math.atan2(b1, a1p)) % 360 if (b1 or a1p) else 0.0
    h2 = math.degrees(math.atan2(b2, a2p)) % 360 if (b2 or a2p) else 0.0
    dl, dc = l2 - l1, c2 - c1
    dh_angle = 0.0
    if c1 * c2:
        dh_angle = h2 - h1
        if dh_angle > 180:
            dh_angle -= 360
        elif dh_angle < -180:
            dh_angle += 360
    dh = 2 * math.sqrt(c1 * c2) * math.sin(math.radians(dh_angle / 2))
    mean_l, mean_cp = (l1 + l2) / 2, (c1 + c2) / 2
    if not c1 * c2:
        mean_h = h1 + h2
    elif abs(h1 - h2) <= 180:
        mean_h = (h1 + h2) / 2
    else:
        mean_h = (h1 + h2 + 360) / 2 if h1 + h2 < 360 else (h1 + h2 - 360) / 2
    t = (1 - 0.17 * math.cos(math.radians(mean_h - 30)) + 0.24 * math.cos(math.radians(2 * mean_h))
         + 0.32 * math.cos(math.radians(3 * mean_h + 6))
         - 0.20 * math.cos(math.radians(4 * mean_h - 63)))
    rotation = 30 * math.exp(-(((mean_h - 275) / 25) ** 2))
    rc = 2 * math.sqrt(mean_cp ** 7 / (mean_cp ** 7 + 25.0 ** 7))
    sl = 1 + 0.015 * (mean_l - 50) ** 2 / math.sqrt(20 + (mean_l - 50) ** 2)
    sc, sh = 1 + 0.045 * mean_cp, 1 + 0.015 * mean_cp * t
    rt = -math.sin(math.radians(2 * rotation)) * rc
    return math.sqrt((dl / (light_weight * sl))**2 + (dc / sc)**2 + (dh / sh)**2
                     + rt * (dc / sc) * (dh / sh))


def colour_is_wrong(expected, seen, plate_light=50.0):
    """
    Only gross differences between two L*a*b* colours: another hue, grey for a vivid colour, or black for white.
    `plate_light` is the plate's L* in the same picture: in a dim one, a white part can look dark grey.
    """
    le, ae, be = expected
    ls, a_s, bs = seen
    chroma_e, chroma_s = math.hypot(ae, be), math.hypot(a_s, bs)
    if chroma_e > 25 and chroma_s > 18:
        turn = abs(math.degrees(math.atan2(be, ae) - math.atan2(bs, a_s))) % 360
        if min(turn, 360 - turn) > 60:
            return True
    if chroma_e > 45 and chroma_s < 12:
        return True
    if chroma_e < 10 and chroma_s > 40:
        return True
    if chroma_e >= 12 or chroma_s >= 18:
        return False
    return (le > 80 and ls < 35 and plate_light > 20) or (le < 20 and ls > 70)


# ---------------------------------------------------------------------------
# The judgement
# ---------------------------------------------------------------------------

def _spread(items, limit):
    if len(items) <= limit:
        return items
    step = len(items) / limit
    return [items[int(k * step)] for k in range(limit)]


def _middle(samples):
    n = len(samples)
    return tuple(sorted(s[c] for s in samples)[n // 2] for c in range(3))


def _pixels(h, spots, width, height):
    out = []
    for i, j in spots:
        at = project(h, i + 0.5, j + 0.5)
        if at and 0 <= at[0] < 1 and 0 <= at[1] < 1:
            out.append((int(at[0] * width), int(at[1] * height), at[0], at[1], i, j))
    return out


def _open(frames, heads_at, i, j):
    """The pictures in which the print head was not over the spot (bed mm). `heads_at` holds each picture's nozzle places."""
    if not heads_at:
        return frames
    near = HEAD_HIDES_MM * HEAD_HIDES_MM
    return [frame for frame, places in zip(frames, heads_at)
            if all((i + 0.5 - x) ** 2 + (j + 0.5 - y) ** 2 > near for x, y in places)]


def _read(frames, px, py):
    """
    The middle colour of a spot over the pictures; None when no two of them agree, because something moved
    across it. With three pictures a moving head that covers a spot once does not count.
    """
    if not frames:
        return None
    values = [frame.pixel(px, py) for frame in frames]
    if len(values) > 1:
        light = sorted((r + g + b) / 3 for r, g, b in values)
        if min(b - a for a, b in zip(light, light[1:])) > UNSTABLE:
            return None
    return _middle(values)


def _plate(frames, h, grown, width, height, box, heads_at=None):
    """Bare plate near a head's printing: at least 6 mm from anything printed, close to the head's own spots."""
    x0, y0, x1, y1 = box
    near, far = [], []
    for j in range(8, GRID - 8, 3):
        row = grown[j]
        for i in range(8, GRID - 8, 3):
            if row >> i & 1:
                continue
            (near if x0 - 35 <= i <= x1 + 35 and y0 - 35 <= j <= y1 + 35 else far).append((i, j))
    chosen = near if len(near) >= 60 else near + far
    values = [c for c in (_read(_open(frames, heads_at, i, j), px, py) for px, py, _u, _v, i, j in
                          _pixels(h, _spread(chosen, 500), width, height)) if c is not None]
    return values


def judge(frames, first, h, colours, heads_at=None):
    """
    What the pictures show for each head of the first layer. `frames` are pictures of one size taken a few
    seconds apart (the middle value hides a moving head), `first` is `read_first_layer`'s answer, `h` the bed to
    picture map and `colours` {"T0": "#rrggbb" or None}. `heads_at` gives, for each picture, the places (bed mm)
    the nozzle was as it was taken: spots behind the print head are left out of that picture. Returns {"verdict", "heads", "dots"}; verdict is "look"
    (something is wrong), "ok" (every head is there in its colour) or "cannot_tell".
    """
    width, height = frames[0].width, frames[0].height
    grown = _grown(first["paint"], 6)
    heads, dots, measured = [], [], []
    for tool in first["tools"]:
        name = f"T{tool}"
        spots = sorted(interior(first["cells"][tool]))
        if len(spots) < 30:
            spots = sorted(first["cells"][tool])
        spots = _spread(spots, MAX_SAMPLES)
        expected = parse_hex(colours.get(name))
        head = {
            "tool": name, "expected": to_hex(expected) if expected else None, "seen": None,
            "coverage": None, "samples": 0, "verdict": "not_in_view"
        }
        heads.append(head)
        inside = _pixels(h, spots, width, height)
        if len(inside) < max(10, 0.6 * len(spots)):
            continue
        read = [(_read(_open(frames, heads_at, i, j), px, py), u, v)
                for px, py, u, v, i, j in inside]
        values = [(c, u, v) for c, u, v in read if c is not None]
        if len(values) < max(10, 0.4 * len(inside)):
            head["verdict"] = "hidden"
            continue
        box = (min(i for i, _ in spots), min(j for _, j in spots), max(i for i, _ in spots),
               max(j for _, j in spots))
        plate = _plate(frames, h, grown, width, height, box, heads_at)
        if len(plate) < 30:
            head["verdict"] = "hidden"
            continue
        plate_lab = lab(_middle(plate))
        noise = sorted(de2000(lab(c), plate_lab) for c in _spread(plate, 200))
        threshold = max(MIN_DIFFERENCE, min(22.0, noise[int(0.9 * (len(noise) - 1))] + 3.0))
        seen = _middle([c for c, _u, _v in values])
        seen_lab = lab(seen)
        flags = [de2000(lab(c), plate_lab) > threshold for c, _u, _v in values]
        coverage = sum(flags) / len(flags)
        head.update(seen=to_hex(seen), coverage=round(coverage, 3), samples=len(values))
        dots.extend((u, v, 1 if on else 0, name) for (_c, u, v), on in zip(values, flags))
        on = [c for (c, _u, _v), flag in zip(values, flags) if flag]
        visible = de2000(lab(_middle(on)), plate_lab) if on else 0.0
        measured.append((head, tool, expected, seen, plate_lab, threshold, coverage, visible))
    light = _light(measured)
    for head, tool, expected, seen, plate_lab, threshold, coverage, visible in measured:
        head["verdict"] = _verdict(expected, lab(seen), plate_lab, coverage, visible, threshold,
                                   light)
        if head["verdict"] == "ok":
            worst, blocked = _worst_part(frames, first, tool, h, width, height, plate_lab,
                                         threshold, heads_at)
            if worst is not None and worst < 0.55:
                head["verdict"] = "patchy"
            elif blocked:
                # one of its parts was behind the print head: not judged, so not passed
                head["verdict"] = "hidden"
    _find_swaps(heads)
    return {"verdict": _overall(heads), "heads": heads, "dots": _spread(dots, 1200)}


def _light(measured):
    """
    How the pictures show the heads that are clearly there against the file's colours: a gain for red, green and
    blue (brightness and the camera's colour cast), or None when no head says.
    """
    gains = [[], [], []]
    for _head, _tool, expected, seen, _plate_lab, _threshold, coverage, _visible in measured:
        if not expected or coverage < COVERED or sum(expected) <= 180:
            continue
        overall = sum(seen) / sum(expected)
        for c in range(3):
            gains[c].append(seen[c] / expected[c] if expected[c] > 60 else overall)
    return tuple(sorted(g)[len(g) // 2] for g in gains) if gains[0] else None


def shows_against(expected, plate, light=None):
    """
    How far the file's colour would differ from the plate (L*a*b*) in these pictures: under the light the other
    heads show, or, when none says, the least over a range of brightnesses.
    """
    lights = (light,) if light else tuple((k, k, k) for k in EXPOSURES)
    return min(
        de2000(lab(tuple(min(255, int(c * g)) for c, g in zip(expected, gain))), plate)
        for gain in lights
    )


def _verdict(expected, seen, plate, coverage, visible, threshold, light=None):
    """`visible` is how far the spots that differ from the plate differ: a part that shows in places is patchy."""
    if max(seen[0], plate[0]) < 12:
        return "too_dark"
    if coverage >= COVERED:
        return "colour" if expected and colour_is_wrong(lab(expected), seen, plate[0]) else "ok"
    # A colour that could pass for the plate in this light is never "missing" or "patchy": it is "cannot tell".
    if expected:
        shows = shows_against(expected, plate, light) >= MUST_SHOW
    else:
        shows = visible >= threshold + 8
    if not shows:
        return "cannot_tell"
    return "patchy" if coverage >= NOTHING else "missing"


def _worst_part(frames, first, tool, h, width, height, plate_lab, threshold, heads_at=None):
    """
    With several objects on a head, one missing object hides in the head's average: judge each alone. Returns the
    worst share of an object that shows, and whether the print head hid most of one of them.
    """
    parts = [spots for (t, _obj), spots in first["parts"].items() if t == tool]
    if len(parts) < 2:
        return None, False
    worst, blocked = None, False
    for spots in parts[:32]:
        inner = sorted(interior(spots))
        if len(inner) < 40:
            continue
        spots = [(px, py, _open(frames, heads_at, i, j)) for px, py, _u, _v, i, j in
                 _pixels(h, _spread(inner, 250), width, height)]
        if heads_at and sum(1 for _px, _py, clear in spots if clear) < 0.5 * len(spots):
            blocked = True
        values = [c for c in (_read(clear, px, py) for px, py, clear in spots) if c is not None]
        if len(values) < 20:
            continue
        share = sum(de2000(lab(c), plate_lab) > threshold for c in values) / len(values)
        worst = share if worst is None else min(worst, share)
    return worst, blocked


def _find_swaps(heads):
    """
    Two heads loaded the wrong way round show the other's colour. The light moves both colours alike, so the
    difference between the two places is compared with the difference the file asks for: the opposite direction
    means swapped.
    """
    seen = [
        x for x in heads
        if x["expected"] and x["seen"] and x["verdict"] in ("ok", "colour", "cannot_tell")
    ]
    pairs = []
    for first, second in itertools.combinations(seen, 2):
        if ("ok" not in (first["verdict"], second["verdict"])
                and "colour" not in (first["verdict"], second["verdict"])):
            continue
        want = [
            a - b
            for a, b in zip(lab(parse_hex(first["expected"])), lab(parse_hex(second["expected"])))
        ]
        got = [a - b for a, b in zip(lab(parse_hex(first["seen"])), lab(parse_hex(second["seen"])))]
        wanted, found = math.hypot(*want), math.hypot(*got)
        if wanted < 25 or found < max(12.0, 0.25 * wanted):
            continue
        match = sum(a * b for a, b in zip(want, got)) / (wanted * found)
        if match < -0.6:
            pairs.append((match, first, second))
    for _match, first, second in sorted(pairs, key=lambda p: p[0]):
        if first["verdict"] != "swapped" and second["verdict"] != "swapped":
            first["verdict"] = second["verdict"] = "swapped"
            first["with"], second["with"] = second["tool"], first["tool"]


def _overall(heads):
    if any(x["verdict"] in BAD for x in heads):
        return "look"
    return "ok" if heads and all(x["verdict"] == "ok" for x in heads) else "cannot_tell"


HEADLINES = {
    "look": "The first layer needs a look.",
    "ok": "The first layer looks right.",
    "cannot_tell": "The camera could not judge all of the first layer.",
}


def headline(verdict, rows):
    """The one sentence on top. Two heads the wrong way round are named there, with what to do, when nothing else is wrong."""
    swapped = sorted((row for row in rows if row["verdict"] == "swapped"), key=lambda r: r["tool"])
    if (len(swapped) == 2
            and not any(row["verdict"] in BAD and row["verdict"] != "swapped" for row in rows)):
        return f"{swapped[0]['head']} and {swapped[1]['head']} look swapped. Check which spool is in which head."
    return HEADLINES[verdict]


def say(head, other=None, verdict=None, coloured=True):
    """One sentence about one head; `head` and `other` are the names shown to the person (T0 to T3)."""
    if verdict == "ok" and not coloured:
        return f"{head} is there. The file gives no colour, so only the plastic was checked."
    if verdict == "ok":
        return f"{head} is there and its colour looks right."
    if verdict == "missing":
        return f"Nothing shows where {head} should have printed. Check that it is feeding and the part has not lifted."
    if verdict == "patchy":
        return f"Part of {head}'s first layer is missing. Check that the part is stuck down and the filament feeds."
    if verdict == "colour":
        return f"{head} printed a different colour from the file. Check which spool is loaded."
    if verdict == "swapped":
        return f"{head} shows the colour meant for {other}."
    if verdict == "cannot_tell":
        return f"The camera cannot tell {head}'s colour from the plate."
    if verdict == "hidden":
        return f"Something was in front of {head}'s part. Check again in a moment."
    if verdict == "too_dark":
        return f"It is too dark to judge {head}. Turn on the chamber light and check again."
    return f"{head}'s part is outside the camera picture."


# ---------------------------------------------------------------------------
# The setup shapes: print them once, then pick each in the camera picture
# ---------------------------------------------------------------------------

def setup_points(first):
    """The centres of the four setup shapes as the file places them, in ORDER (bed mm); None for any other file."""
    spots = set()
    for found in first["cells"].values():
        spots |= found
    islands = []
    while spots:
        start = spots.pop()
        island, queue = {start}, [start]
        while queue:
            i, j = queue.pop()
            for near in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1), (i + 1, j + 1),
                         (i - 1, j - 1), (i + 1, j - 1), (i - 1, j + 1)):
                if near in spots:
                    spots.remove(near)
                    island.add(near)
                    queue.append(near)
        if len(island) >= 60:
            islands.append(island)
        if len(islands) > 4:
            return None
    named = {}
    for island in islands:
        xs, ys = [i for i, _ in island], [j for _, j in island]
        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        fill = len(island) / ((max(xs) - min(xs) + 1) * (max(ys) - min(ys) + 1))
        if (int(round(cx)), int(round(cy))) not in island:
            shape = "ring"
        else:
            shape = "square" if fill > 0.87 else "circle" if fill > 0.68 else "triangle"
        named[shape] = (round(cx + 0.5, 2), round(cy + 0.5, 2))
    if len(islands) != 4 or sorted(named) != sorted(ORDER):
        return None
    return [named[shape] for shape in ORDER]


def _prism(outline, hole, height):
    """Triangles of a flat shape `height` thick: `outline` and `hole` are matching counter-clockwise loops."""
    triangles = []
    n = len(outline)

    def quad(a, b, c, d):
        triangles.append((a, b, c))
        triangles.append((a, c, d))

    for k in range(n):
        (ax, ay), (bx, by) = outline[k], outline[(k + 1) % n]
        quad((ax, ay, 0.0), (bx, by, 0.0), (bx, by, height), (ax, ay, height))
    if hole:
        for k in range(n):
            (ax, ay), (bx, by) = hole[k], hole[(k + 1) % n]
            (ox, oy), (px, py) = outline[k], outline[(k + 1) % n]
            quad((bx, by, 0.0), (ax, ay, 0.0), (ax, ay, height), (bx, by, height))
            quad((ox, oy, height), (px, py, height), (bx, by, height), (ax, ay, height))
            quad((px, py, 0.0), (ox, oy, 0.0), (ax, ay, 0.0), (bx, by, 0.0))
    else:
        cx, cy = sum(p[0] for p in outline) / n, sum(p[1] for p in outline) / n
        for k in range(n):
            (ax, ay), (bx, by) = outline[k], outline[(k + 1) % n]
            triangles.append(((cx, cy, height), (ax, ay, height), (bx, by, height)))
            triangles.append(((cx, cy, 0.0), (bx, by, 0.0), (ax, ay, 0.0)))
    return triangles


def _round(cx, cy, r, n=48):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n))
            for k in range(n)]


def setup_stl(height=0.4):
    """Four flat shapes about 180 mm apart, as one binary STL. A slicer centres it on the plate."""
    side = 30.0
    tall = side * math.sqrt(3) / 2
    triangle = [(225 - side / 2, 225 - tall / 3), (225 + side / 2, 225 - tall / 3),
                (225.0, 225 + 2 * tall / 3)]
    square = [(33.0, 33.0), (57.0, 33.0), (57.0, 57.0), (33.0, 57.0)]
    triangles = (_prism(square, None, height) + _prism(_round(225, 45, 12), None, height)
                 + _prism(triangle, None, height)
                 + _prism(_round(45, 225, 14), _round(45, 225, 7), height))
    out = [b"Deja Vu1 camera setup shapes".ljust(80, b" "), struct.pack("<I", len(triangles))]
    for a, b, c in triangles:
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        out.append(struct.pack("<12fH", nx / length, ny / length, nz / length, *a, *b, *c, 0))
    return b"".join(out)
